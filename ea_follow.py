"""Master/follower routing contract shared by the three Python bridges."""
from __future__ import annotations

import json
import math
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ea_logging import log_scope

MASTER_GLOB = "master_action_*.json"
FOLLOW_GLOB = "follow_*.json"
DEFAULT_FOLLOW_TTL_SEC = 45
SNAPSHOT_MAX_AGE_SEC = 90
FOLLOW_ACTIONS = {"OPEN", "PLACE_LIMIT", "CANCEL_ORDER", "MODIFY_SL", "CLOSE"}
_ROLE_WARN_STATE: dict[tuple[str, ...], str] = {}
_STALE_FOLLOWER_WARNED: dict[tuple[str, ...], set[str]] = {}


def _log(logger: Any | None, level: str, tag: str, message: str) -> None:
    if logger is not None:
        unbind = getattr(logger, "unbind", None)
        if callable(unbind):
            unbind()
        logger.log(level, tag, message)


def _read_json_dict(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    return value if isinstance(value, dict) else None


def _atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    data = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    temp = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        for attempt in range(4):
            try:
                os.replace(temp, path)
                return
            except PermissionError:
                if attempt == 3:
                    raise
                time.sleep(0.05 * (2 ** attempt))
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass


def _positive_number(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return False
    return math.isfinite(number) and number > 0


def _has_text(value: Any) -> bool:
    return value is not None and not isinstance(value, bool) and bool(str(value).strip())


def _safe_event_id(value: Any) -> str:
    text = str(value).strip()
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", text).strip("._")
    return safe or "event"


def _snapshot_epoch(snapshot: Any) -> float:
    if not isinstance(snapshot, dict):
        return 0.0
    for key in ("timestamp_epoch", "timestamp"):
        value = snapshot.get(key)
        if value is None or isinstance(value, bool):
            continue
        number: float | None = None
        if isinstance(value, (int, float)):
            number = float(value)
        elif isinstance(value, str):
            raw = value.strip()
            if not raw:
                continue
            try:
                number = float(raw)
            except ValueError:
                try:
                    parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    number = parsed.timestamp()
                except (ValueError, OverflowError):
                    continue
        if number is not None and math.isfinite(number) and number > 0:
            return number
    return 0.0


def is_follow_pair(snapshot: Any) -> bool:
    return isinstance(snapshot, dict) and snapshot.get("follow_master") is True


def _snapshot_fresh(snapshot: Any, now: float) -> bool:
    epoch = _snapshot_epoch(snapshot)
    return epoch > 0 and -5.0 <= float(now) - epoch <= SNAPSHOT_MAX_AGE_SEC


def resolve_roles(snapshots: dict[Path, dict]) -> dict[str, Any]:
    followers: list[Path] = []
    masters: list[Path] = []
    for path, snapshot in (snapshots or {}).items():
        if is_follow_pair(snapshot):
            followers.append(path)
        else:
            masters.append(path)
    if not followers:
        state, routing = "LEGACY", False
    elif not masters:
        state, routing = "NO_MASTER", False
    elif len(masters) == 1:
        state, routing = "FOLLOW", True
    else:
        state, routing = "MULTI_MASTER", False
    return {
        "followers": followers,
        "masters": masters,
        "routing": routing,
        "state": state,
    }


def validate_master_action(event: Any) -> str | None:
    if not isinstance(event, dict):
        return "invalid_event"
    action = event.get("action")
    if not isinstance(action, str) or action not in FOLLOW_ACTIONS:
        return "invalid_action"
    if not _has_text(event.get("event_id")):
        return "missing_event_id"
    if not _has_text(event.get("symbol")):
        return "missing_symbol"
    if action in {"OPEN", "PLACE_LIMIT"}:
        if event.get("side") not in {"BUY", "SELL"}:
            return "invalid_side"
        if not _positive_number(event.get("lot")):
            return "invalid_lot"
        if not _positive_number(event.get("sl_price")) or not _positive_number(event.get("tp_price")):
            return "invalid_sl_tp"
        if action == "PLACE_LIMIT" and not _positive_number(event.get("entry_price")):
            return "invalid_entry_price"
    elif action == "MODIFY_SL":
        if not _positive_number(event.get("new_sl_price")):
            return "invalid_new_sl_price"
    return None


def _order_type(action: str, event: dict[str, Any]) -> str:
    value = event.get("order_type")
    if isinstance(value, str) and value.strip():
        return value.strip().upper()
    if action == "PLACE_LIMIT":
        return "LIMIT"
    if action == "OPEN":
        return "MARKET"
    return ""


def fanout_action(
    master_action: dict[str, Any],
    followers: list[Path],
    snapshots: dict[Path, dict],
    now: float,
    ttl_sec: float = DEFAULT_FOLLOW_TTL_SEC,
    logger: Any | None = None,
) -> dict[Path, str]:
    current = float(now)
    event_id = str(master_action.get("event_id", "")).strip()
    action = str(master_action.get("action", "")).strip()
    payload: dict[str, Any] = {
        "event_id": master_action.get("event_id"),
        "account_key": "",
        "action": action,
        "symbol": master_action.get("symbol", ""),
        "side": master_action.get("side", ""),
        "order_type": _order_type(action, master_action),
        "lot": master_action.get("lot", 0.0),
        "fill_price": master_action.get("fill_price", 0.0),
        "entry_price": master_action.get("entry_price", 0.0),
        "sl_price": master_action.get("sl_price", 0.0),
        "tp_price": master_action.get("tp_price", 0.0),
        "new_sl_price": master_action.get("new_sl_price", 0.0),
        "timestamp": master_action.get("timestamp", int(current)),
        "expires_at": int(current + float(ttl_sec)),
        "reason": master_action.get("reason", ""),
    }
    results: dict[Path, str] = {}
    sequence = int(current * 1000)
    for raw_follower in followers or []:
        follower = Path(raw_follower)
        snapshot = None
        if isinstance(snapshots, dict):
            snapshot = snapshots.get(follower, snapshots.get(raw_follower))
        follower_id = log_scope(follower, snapshot if isinstance(snapshot, dict) else None)[0]
        fresh = _snapshot_fresh(snapshot, current)
        if not fresh:
            results[follower] = "skipped_offline"
            _log(
                logger, "WARN", "FOLLOW",
                f"follow_skipped event_id={event_id} action={action} "
                f"result=skipped_offline follower_id={follower_id}",
            )
            continue
        follower_account_key = snapshot.get("account_key", "") if isinstance(snapshot, dict) else ""
        payload["account_key"] = follower_account_key if isinstance(follower_account_key, str) else ""
        name = f"follow_{sequence}_{_safe_event_id(event_id)}.json"
        try:
            _atomic_write_json(follower / name, payload)
        except OSError:
            results[follower] = "write_failed"
            _log(
                logger, "WARN", "FOLLOW",
                f"follow_write_failed event_id={event_id} action={action} "
                f"result=write_failed follower_id={follower_id}",
            )
            continue
        results[follower] = "written"
        _log(
            logger, "INFO", "FOLLOW",
            f"follow_written event_id={event_id} action={action} "
            f"result=written follower_id={follower_id}",
        )
    return results


def list_master_action_files(io_dir: Path) -> list[Path]:
    try:
        return sorted(
            path for path in Path(io_dir).glob(MASTER_GLOB) if path.is_file()
        )
    except OSError:
        return []


def next_follow_file(io_dir: Path) -> Path | None:
    try:
        files = sorted(
            path for path in Path(io_dir).glob(FOLLOW_GLOB)
            if path.is_file() and path.name != "follow_seen.json"
        )
    except OSError:
        return None
    return files[0] if files else None


def _ttl_sec(config: dict[str, Any]) -> float:
    value = config.get("follow_ttl_sec", DEFAULT_FOLLOW_TTL_SEC)
    if isinstance(value, bool):
        return DEFAULT_FOLLOW_TTL_SEC
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_FOLLOW_TTL_SEC
    if not math.isfinite(number) or number < 0:
        return DEFAULT_FOLLOW_TTL_SEC
    return number


def _poll_sec(config: dict[str, Any]) -> float:
    value = config.get("poll_sec", 15)
    if isinstance(value, bool):
        return 15.0
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return 15.0
    if not math.isfinite(number) or number <= 0:
        return 15.0
    return number


def _config_positive(config: dict[str, Any], key: str, default: float) -> float:
    value = config.get(key, default)
    if isinstance(value, bool) or value is None:
        return float(default)
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return float(default)
    if not math.isfinite(number) or number <= 0:
        return float(default)
    return number


def _per_dir_timeout_budget(config: dict[str, Any]) -> float:
    """Worst-case model blocking estimate for one discovered channel directory.

    Entry/decision round: max(timeout_sec, fast_timeout_sec + deep_timeout_sec).
    Review/manage round: max(timeout_sec, deep_timeout_sec, review_timeout_sec).
    """
    timeout_sec = _config_positive(config, "timeout_sec", 60.0)
    fast_timeout = _config_positive(config, "fast_timeout_sec", 15.0)
    deep_timeout = _config_positive(config, "deep_timeout_sec", 60.0)
    review_timeout = _config_positive(config, "review_timeout_sec", 0.0)
    entry_round = max(timeout_sec, fast_timeout + deep_timeout)
    review_round = max(timeout_sec, deep_timeout, review_timeout)
    return entry_round + review_round


def _grace_sec(config: dict[str, Any], dir_count: int = 1) -> float:
    override = config.get("follow_event_grace_sec")
    if not isinstance(override, bool) and override is not None:
        try:
            number = float(override)
        except (TypeError, ValueError, OverflowError):
            number = 0.0
        if math.isfinite(number) and number > 0:
            return number
    try:
        count = max(0, int(dir_count))
    except (TypeError, ValueError, OverflowError):
        count = 1
    per_dir = _per_dir_timeout_budget(config)
    poll = _poll_sec(config)
    return max(
        2.0 * _ttl_sec(config),
        2.0 * poll,
        30.0,
        count * per_dir + 2.0 * poll + 30.0,
    )


def _event_timestamp(event: dict[str, Any]) -> float:
    value = event.get("timestamp")
    if isinstance(value, bool) or value is None:
        return 0.0
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return number if math.isfinite(number) and number > 0 else 0.0


def _remove_master_event(
    path: Path, logger: Any | None, event_id: str, action: str
) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        return
    except OSError:
        _log(
            logger, "WARN", "FOLLOW",
            f"master_action_delete_failed event_id={event_id} action={action} "
            "result=delete_failed",
        )


def _discard_master_actions(io_dirs: list[Path]) -> None:
    """Drop stale master events in non-FOLLOW states without routing or logging."""
    for io_dir in io_dirs:
        for path in list_master_action_files(io_dir):
            try:
                path.unlink()
            except OSError:
                continue


def dispatch_master_actions(
    io_dirs: list[Path],
    config: dict,
    now: float,
    logger: Any | None = None,
) -> dict[str, Any]:
    config = config if isinstance(config, dict) else {}
    dirs = [Path(item) for item in (io_dirs or [])]
    current = float(now)
    all_snapshots: dict[Path, dict] = {}
    for io_dir in dirs:
        snapshot = _read_json_dict(io_dir / "snapshot.json")
        if isinstance(snapshot, dict):
            all_snapshots[io_dir] = snapshot
    fresh_snapshots = {
        io_dir: snapshot for io_dir, snapshot in all_snapshots.items()
        if _snapshot_fresh(snapshot, current)
    }
    roles = resolve_roles(fresh_snapshots)
    result: dict[str, Any] = {
        **roles,
        "processed": [],
        "results": {},
    }
    state = roles["state"]
    state_key = tuple(sorted(os.path.abspath(str(item)) for item in dirs))
    previous_state = _ROLE_WARN_STATE.get(state_key)
    _ROLE_WARN_STATE[state_key] = state
    previous_stale = _STALE_FOLLOWER_WARNED.get(state_key, set())
    current_stale: set[str] = set()
    for io_dir, snapshot in all_snapshots.items():
        if not is_follow_pair(snapshot) or _snapshot_fresh(snapshot, current):
            continue
        absolute = os.path.abspath(str(io_dir))
        current_stale.add(absolute)
        if logger is not None and absolute not in previous_stale:
            follower_id = log_scope(io_dir, snapshot)[0]
            _log(
                logger, "WARN", "FOLLOW",
                f"follow_skipped event_id=- action=- result=skipped_offline "
                f"follower_id={follower_id}",
            )
    if logger is not None:
        _STALE_FOLLOWER_WARNED[state_key] = current_stale
    else:
        _STALE_FOLLOWER_WARNED.pop(state_key, None)
    if state != "FOLLOW":
        grace_sec = _grace_sec(config, len(dirs))
        for io_dir in dirs:
            for path in list_master_action_files(io_dir):
                event = _read_json_dict(path)
                stamp = _event_timestamp(event) if isinstance(event, dict) else 0.0
                if stamp > 0 and stamp < current - grace_sec:
                    _remove_master_event(path, logger, "-", "-")
    if state == "LEGACY":
        return result
    if state == "NO_MASTER":
        if previous_state != state:
            _log(logger, "WARN", "FOLLOW", "follow_no_master")
        return result
    if state == "MULTI_MASTER":
        if previous_state != state:
            _log(logger, "WARN", "FOLLOW", "follow_multiple_masters")
        return result
    master = roles["masters"][0]
    followers = roles["followers"]
    ttl_sec = _ttl_sec(config)
    grace_sec = _grace_sec(config, len(dirs))
    for path in list_master_action_files(master):
        event = _read_json_dict(path)
        if not isinstance(event, dict):
            _log(
                logger, "WARN", "FOLLOW",
                f"master_action_invalid result=read_failed file={path.name}",
            )
            _remove_master_event(path, logger, "-", "-")
            continue
        event_id = str(event.get("event_id", "")).strip()[:64] or "-"
        action = str(event.get("action", "")).strip()[:32] or "-"
        error = validate_master_action(event)
        if error is None:
            stamp = _event_timestamp(event)
            if stamp <= 0 or stamp < current - grace_sec or stamp > current + 5.0:
                error = "expired"
        if error is not None:
            _log(
                logger, "WARN", "FOLLOW",
                f"master_action_invalid event_id={event_id} action={action} "
                f"result=rejected reason={error}",
            )
            _remove_master_event(path, logger, event_id, action)
            continue
        outcomes = fanout_action(
            event, followers, all_snapshots, current, ttl_sec=ttl_sec, logger=logger
        )
        result["processed"].append(event_id)
        result["results"][event_id] = {
            str(follower): outcome for follower, outcome in outcomes.items()
        }
        _remove_master_event(path, logger, event_id, action)
    return result
