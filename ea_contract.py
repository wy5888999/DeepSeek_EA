"""Shared bridge contract for the three independently packaged EAs."""
from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
import sqlite3
from typing import Any


def terminal_files_dirs() -> list[Path]:
    """Discover current-user terminals. Portable Windows installs use an explicit path."""
    override = os.environ.get("MT5_TERMINAL_FILES", "").strip()
    if override:
        return [Path(override)]
    home = Path.home()
    found = []

    def children(parent: Path, boundary: Path) -> list[Path]:
        try:
            if parent.resolve().is_relative_to(boundary.resolve()) and parent.is_dir():
                return sorted(parent.iterdir())
        except (OSError, RuntimeError):
            pass
        return []

    def add(instance: Path, boundary: Path) -> None:
        files = instance / "MQL5" / "Files"
        try:
            if files.resolve().is_relative_to(boundary.resolve()) and files.is_dir() and files not in found:
                found.append(files)
        except (OSError, RuntimeError):
            pass

    def scan(root: Path, boundary: Path) -> None:
        for instance in children(root, boundary):
            if instance.name.lower() not in {"common", "community"}:
                add(instance, boundary)

    if os.name == "nt":
        for name, subdir in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local")):
            base = Path(os.environ.get(name, "").strip() or home / "AppData" / subdir)
            try:
                if not base.resolve().is_relative_to(home.resolve()):
                    continue
            except (OSError, RuntimeError):
                continue
            scan(base / "MetaQuotes" / "Terminal", base)
            for vendor in children(base, base):
                if vendor.name.lower() != "metaquotes":
                    scan(vendor / "Terminal", base)
    else:
        support = home / "Library" / "Application Support"
        bottles = [support / "net.metaquotes.wine.metatrader5", home / ".wine"]
        bottles.extend(children(support / "CrossOver" / "Bottles", home))
        for bottle in bottles:
            drive = bottle / "drive_c"
            for name in ("Program Files", "Program Files (x86)"):
                for child in children(drive / name, home):
                    add(child, home)
                    add(child / "MetaTrader 5", home)
            for user in children(drive / "users", home):
                scan(user / "AppData" / "Roaming" / "MetaQuotes" / "Terminal", home)
    return found


class InstanceLockError(RuntimeError):
    """Raised when another bridge instance already holds the single-instance lock."""


class InstanceLock:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._stream = None
        self._locked = False

    def release(self) -> None:
        stream = self._stream
        self._stream = None
        if stream is None:
            return
        try:
            if self._locked:
                if os.name == "nt":
                    import msvcrt
                    try:
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                    except OSError:
                        pass
                else:
                    import fcntl
                    try:
                        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
                    except OSError:
                        pass
        finally:
            self._locked = False
            try:
                stream.close()
            except OSError:
                pass

    def __enter__(self) -> "InstanceLock":
        return self

    def __exit__(self, *_exc) -> bool:
        self.release()
        return False


def acquire_instance_lock(path: Path) -> InstanceLock:
    """Acquire a non-blocking cross-platform exclusive lock file for one bridge per version."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = open(path, "a+b")
    locked = False
    try:
        if os.name == "nt":
            import msvcrt
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                locked = True
            except OSError as exc:
                raise InstanceLockError(str(path)) from exc
        else:
            import fcntl
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
            except OSError as exc:
                raise InstanceLockError(str(path)) from exc
            try:
                stream.seek(0)
                stream.truncate()
                stream.write(str(os.getpid()).encode("ascii"))
                stream.flush()
            except OSError:
                pass
        lock = InstanceLock(path)
        lock._stream = stream
        lock._locked = locked
        return lock
    except Exception:
        if locked:
            try:
                if os.name == "nt":
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        try:
            stream.close()
        except OSError:
            pass
        raise


def active_channels(bases: list[Path], name: str) -> list[Path]:
    explicit = os.environ.get("MT5_TERMINAL_FILES", "").strip()
    found = []
    for base in bases:
        target = base / name
        snapshot = target / "snapshot.json"
        try:
            if not explicit and not snapshot.resolve().is_relative_to(base.resolve()):
                continue
            if snapshot.is_file():
                found.append(target)
        except (OSError, RuntimeError):
            continue
    return found


def entry_context(snapshot, features, config):
    from indicators import entry_bias, market_mode, range_signal
    from ea_scalping import evaluate_scalping_entry

    scalp = evaluate_scalping_entry(snapshot, features, config)
    mode = market_mode(features, config, scalp=scalp)
    bias = entry_bias(features)
    signal = range_signal(snapshot, features, config) if mode == "RANGE" else {}
    return {
        "market_mode": mode,
        "entry_bias": bias,
        "range_trigger": signal.get("trigger") or "",
        "range_direction": signal.get("action") or "",
        "scalping_event": scalp.get("event") or "",
        "scalping_side": scalp.get("action") if scalp.get("action") in {"BUY", "SELL"} else "",
        "quality_score": scalp.get("quality_score", 0),
        "session": scalp.get("session", "UNKNOWN"),
        "vol_regime": scalp.get("vol_regime", "UNKNOWN"),
    }


def entry_identity(snapshot, context, bar_key):
    return [snapshot.get("account_key", ""), snapshot.get("symbol"), bar_key,
            context["market_mode"], context["entry_bias"],
            context["range_direction"], context["range_trigger"]]


def range_limits(snapshot: dict[str, Any], config: dict[str, Any]) -> dict[str, float]:
    from indicators import range_stats, _cfg_number

    stats = range_stats(snapshot, config)
    if not stats.get("ready") or not stats.get("atr14"):
        return {}
    low = _cfg_number(config, "min_sl_usd", 1.5)
    high = _cfg_number(config, "max_sl_usd", 15.0)
    buffer = _cfg_number(config, "range_sl_buffer_atr") * stats["atr14"]
    if low <= 0 or high < low or buffer < 0 or not math.isfinite(buffer):
        return {}
    return {"buy_sl_max": stats["range_low"] - buffer,
            "sell_sl_min": stats["range_high"] + buffer,
            "risk_min": low, "risk_max": high,
            "rr_min": max(_cfg_number(config, "range_tp_rr"),
                          _cfg_number(config, "min_risk_reward", 1.2))}


def range_order_valid(snapshot, config, side, reference, sl, tp):
    limits = range_limits(snapshot, config)
    if not limits:
        return False
    if side == "BUY":
        if sl > limits["buy_sl_max"]:
            return False
        risk, reward = reference - sl, tp - reference
    else:
        if sl < limits["sell_sl_min"]:
            return False
        risk, reward = sl - reference, reference - tp
    return (limits["risk_min"] - 1e-9 <= risk <= limits["risk_max"] + 1e-9
            and reward + 1e-9 >= risk * limits["rr_min"])


def account_scope(record, directory):
    key = record.get("account_key")
    if isinstance(key, str) and key.strip():
        return key
    # Old channels have no broker identity. Keep each terminal separate from all new accounts.
    return "channel:" + hashlib.sha256(str(directory.resolve()).encode()).hexdigest()


def receipt_matches(ack, trade):
    return bool(ack and ack.get("unlock") is True and trade.get("position_id")
                and str(ack.get("position_id")) == str(trade["position_id"])
                and ack.get("account_key") == trade["account_key"]
                and ack.get("decision_id") == trade.get("decision_id", ""))


def review_receipt(trade, lesson_id, timestamp):
    return {"account_key": trade["account_key"], "position_id": trade["position_id"],
            "decision_id": trade.get("decision_id", ""), "reviewed_at": timestamp,
            "lesson_id": lesson_id, "unlock": True}


def initialize_journal(db, schema):
    """Replace legacy single-position constraints in one transaction, preserving every old row."""
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 140:
        return
    if version > 140:
        raise sqlite3.DatabaseError("This journal requires a newer bridge")
    db.execute("BEGIN IMMEDIATE")
    try:
        legacy = []
        for table in ("trades", "lessons", "manage_actions"):
            columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
            if columns and "account_key" not in columns:
                db.execute(f"ALTER TABLE {table} RENAME TO prior_{table}")
                legacy.append(table)
        for statement in schema.split(";"):
            if statement.strip():
                db.execute(statement)
        for table in legacy:
            columns = [row[1] for row in db.execute(f"PRAGMA table_info(prior_{table})")]
            common = [row[1] for row in db.execute(f"PRAGMA table_info({table})") if row[1] in columns]
            if set(columns) != set(common):
                raise sqlite3.DatabaseError(f"Unrecognized legacy columns in {table}")
            fields = ",".join(common)
            # NULL account_key identifies preserved, unassigned history. It never matches a live scope.
            db.execute(f"INSERT INTO {table} ({fields}) SELECT {fields} FROM prior_{table}")
            db.execute(f"DROP TABLE prior_{table}")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS trade_decision ON trades(account_key,decision_id) "
                   "WHERE decision_id IS NOT NULL AND decision_id<>''")
        db.execute("PRAGMA user_version=140")
        db.commit()
    except Exception:
        db.rollback()
        raise


def review_status(db: sqlite3.Connection, trade):
    """Return None for new, -1 for identity conflicts and the actual lesson key for committed reviews."""
    pid, decision = str(trade["position_id"]), trade.get("decision_id", "")
    row = db.execute(
        "SELECT t.position_id,t.decision_id,t.ai_review_summary,l.id FROM trades t "
        "LEFT JOIN lessons l ON l.account_key=t.account_key AND l.source_position_id=t.position_id "
        "WHERE t.account_key=? AND (t.position_id=? OR (t.decision_id=? AND ?<>''))",
        (trade["account_key"], pid, decision, decision),
    ).fetchone()
    if row is None:
        return None
    if str(row[0]) != pid or row[1] != decision or not (row[2] or "").strip():
        return -1
    return row[3] or 0


def history_features(trade, features):
    from indicators import entry_bias

    mode = trade.get("market_mode")
    bias = trade.get("entry_bias")
    if not mode and entry_bias(features) in {"BUY", "SELL"}:
        mode, bias = "TREND", entry_bias(features)
    side = trade.get("side")
    trigger = trade.get("range_trigger")
    if mode == "TREND" and bias == side and side in {"BUY", "SELL"}:
        return {**features, "market_mode": mode, "entry_bias": bias, "range_trigger": ""}
    if mode == "RANGE" and bias == "NEUTRAL" and side in {"BUY", "SELL"}:
        return {**features, "market_mode": mode, "entry_bias": bias,
                "range_trigger": trigger if trigger in {"breakout", "meanrev"} else ""}
    return {**features, "market_mode": "UNKNOWN", "entry_bias": "", "range_trigger": ""}


def matching_history(db, features, account_key, include_wins=True):
    from indicators import entry_bias, market_mode

    mode = features.get("market_mode") or market_mode(features)
    side = features.get("entry_bias") or entry_bias(features)
    trigger = ""
    if mode == "RANGE":
        side = features.get("range_direction")
        trigger = features.get("range_trigger")
        if trigger not in {"breakout", "meanrev"}:
            return []
    if mode == "SCALP":
        side = features.get("scalping_side") or side
    if mode not in {"TREND", "RANGE", "SCALP"} or side not in {"BUY", "SELL"}:
        return []
    reason_clause = "t.exit_reason IN ('SL','TP')" if include_wins else "t.exit_reason='SL'"
    return db.execute(
        "SELECT t.*,l.trigger_condition,l.lesson_text,l.regime_tag AS lesson_regime "
        "FROM trades t LEFT JOIN lessons l ON l.account_key=t.account_key AND l.source_position_id=t.position_id "
        "AND l.is_active=1 AND julianday(l.expires_at)>julianday('now') "
        f"WHERE t.account_key=? AND {reason_clause} AND t.side=? AND json_valid(t.entry_indicators_json) "
        "AND json_extract(t.entry_indicators_json,'$.market_mode')=? "
        "AND json_extract(t.entry_indicators_json,'$.entry_bias')=? "
        "AND json_extract(t.entry_indicators_json,'$.range_trigger')=? "
        "ORDER BY t.closed_at DESC, t.rowid DESC LIMIT 200",
        (account_key, side, mode, side if mode == "TREND" else "NEUTRAL", trigger),
    ).fetchall()
