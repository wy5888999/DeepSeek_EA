"""Daily UTF-8 text logs shared by the three Python bridges."""
from __future__ import annotations

import hashlib
import os
import re
import stat
import tempfile
from datetime import datetime
from functools import cache
from pathlib import Path


def local_day(now: float | None = None) -> str:
    stamp = datetime.now() if now is None else datetime.fromtimestamp(now)
    return stamp.strftime("%Y%m%d")


def _timestamp(now: float | None = None) -> str:
    stamp = datetime.now() if now is None else datetime.fromtimestamp(now)
    return stamp.strftime("%Y-%m-%d %H:%M:%S")


def redact(text: str, secrets: list[str] | None = None) -> str:
    cleaned = str(text)
    for secret in secrets or []:
        if secret:
            cleaned = cleaned.replace(str(secret), "***")
    cleaned = cleaned.replace("\r", " ").replace("\n", "\\n")
    cleaned = re.sub(r"(?i)\b(?:authorization\s*:\s*bearer|bearer)\s+\S+|\bsk-[\w-]+", "***", cleaned)
    cleaned = re.sub(r"(?i)\b(api_key|account_key|token|password)\s*[=:]\s*.*?(?=\s+\w+=|$)", r"\1=***", cleaned)
    cleaned = re.sub(r"(?i)\b(io_dir|account)=(?![a-f0-9]{16}(?:\s|$)|-(?:\s|$)).*?(?=\s+\w+=|$)",
                     r"\1=***", cleaned)
    return re.sub(r"(?i)(?:[a-z]:[\\/]|/(?:Users|home|private|var|tmp)/).*?(?=\s+\w+=|$)", "***", cleaned)


def model_name(value: object) -> str:
    return str(value) if re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", str(value)) else "custom"


@cache
def _windows_user_sid() -> str:
    import ctypes
    security = ctypes.windll.advapi32
    kernel = ctypes.windll.kernel32
    token = ctypes.c_void_p()
    process = ctypes.c_void_p(-1)  # GetCurrentProcess pseudo-handle, including on x64
    if not security.OpenProcessToken(process, 8, ctypes.byref(token)):  # TOKEN_QUERY
        raise ctypes.WinError()
    try:
        size = ctypes.c_ulong()
        security.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))  # TokenUser
        user = ctypes.create_string_buffer(size.value)
        if not security.GetTokenInformation(token, 1, user, size, ctypes.byref(size)):
            raise ctypes.WinError()
        sid = ctypes.c_wchar_p()
        if not security.ConvertSidToStringSidW(ctypes.c_void_p.from_buffer(user), ctypes.byref(sid)):
            raise ctypes.WinError()
        try:
            return sid.value
        finally:
            kernel.LocalFree(sid)
    finally:
        kernel.CloseHandle(token)


def _linked(path: Path) -> bool:
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def _private(path: Path) -> None:
    if _linked(path):
        raise OSError("linked log path")
    info = path.stat()
    directory = stat.S_ISDIR(info.st_mode)
    if not directory and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
        raise OSError("invalid log file")
    if os.name != "nt":
        mode = 0o700 if directory else 0o600
        if stat.S_IMODE(info.st_mode) != mode:
            path.chmod(mode)
        return
    # chmod only sets the read-only flag on Windows. Wine needs the actual user SID.
    import ctypes
    acl = ctypes.c_void_p()
    security = ctypes.windll.advapi32
    flags = "OICI" if directory else ""
    sddl = f"D:P(A;{flags};FA;;;{_windows_user_sid()})(A;{flags};FA;;;SY)"
    if not security.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(acl), None):
        raise ctypes.WinError()
    try:
        if not security.SetFileSecurityW(str(path), 0x80000004, acl):  # protected DACL
            raise ctypes.WinError()
    finally:
        ctypes.windll.kernel32.LocalFree(acl)


def _log_directory(directory: Path) -> None:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    _private(directory)


def _cleanup_dir(directory: Path, keep: str) -> bool:
    if not re.fullmatch(r"[0-9]{8}", keep):
        return False
    try:
        datetime.strptime(keep, "%Y%m%d")
        _log_directory(directory)
        for path in directory.iterdir():
            match = re.fullmatch(r"(?:bridge|ea)_([0-9]{8})\.txt", path.name)
            if not match or path.is_symlink() or not path.is_file():
                continue
            day = match[1]
            try:
                datetime.strptime(day, "%Y%m%d")
                if day < keep or (day == keep and path.stat().st_size == 0):
                    path.unlink(missing_ok=True)
            except (OSError, ValueError):
                continue
        return True
    except (OSError, ValueError):
        return False


def log_scope(directory: Path, record: dict | None = None) -> tuple[str, str]:
    data = record or {}
    channel = str(data.get("log_io_id", ""))
    account = str(data.get("log_account_id", ""))
    if re.fullmatch("[a-f0-9]{16}", channel) and re.fullmatch("[a-f0-9]{16}", account):
        return channel, account
    # Old EA snapshots have no log IDs. Keep their fallback local to this terminal.
    location = str(directory.absolute())
    key = data.get("account_key")
    channel = hashlib.sha256(location.encode()).hexdigest()[:16]
    account = hashlib.sha256(f"{location}|{key}".encode()).hexdigest()[:16] if key else "-"
    return channel, account


class DailyLog:
    def __init__(self, directory: Path, source: str, version: str, secrets: list[str] | None = None):
        self.directory = Path(directory)
        self.source = source
        self.version = version
        self.secrets = [item for item in (secrets or []) if item]
        self._cleaned_day = ""
        self.io_dir, self.account = "-", "-"
        self._states = {}
        self._reviews = {}

    def bind(self, directory: Path, record: dict | None = None) -> None:
        self.io_dir, self.account = log_scope(directory, record)

    def unbind(self) -> None:
        self.io_dir, self.account = "-", "-"

    @property
    def context(self) -> str:
        return f"io_dir={self.io_dir} account={self.account}"

    def state(self, state: str, now: float | None = None) -> None:
        stamp = datetime.now().timestamp() if now is None else now
        previous, last = self._states.get(self.io_dir, (None, 0))
        if previous != (self.account, state) or stamp - last >= 300:
            self.log("INFO", "STATE", f"state={state}", now=stamp)
            self._states[self.io_dir] = ((self.account, state), stamp)

    def review_changed(self, trade: dict, result: str) -> bool:
        key = (self.account, str(trade.get("position_id")), trade.get("decision_id"), result, local_day())
        changed = self._reviews.get(self.io_dir) != key
        self._reviews[self.io_dir] = key
        return changed

    def path(self, day: str | None = None) -> Path:
        return self.directory / f"{self.source}_{day or local_day()}.txt"

    def cleanup(self, day: str | None = None) -> None:
        keep = day or local_day()
        if _cleanup_dir(self.directory, keep):
            self._cleaned_day = keep

    def log(self, level: str, tag: str, message: str, now: float | None = None) -> None:
        day = local_day(now)
        if self._cleaned_day != day:
            self.cleanup(day)
            if self._cleaned_day != day:
                return
        path = self.path(day)
        line = f"{_timestamp(now)} | {level} | {tag} | pid={os.getpid()} {self.context} {redact(message, self.secrets)}\n"
        try:
            if _linked(self.directory) or _linked(path):
                return
            with open(path, "a", encoding="utf-8", newline="\n", opener=_open_log) as stream:
                _private(path)
                if os.fstat(stream.fileno()).st_size == 0:
                    stream.write(f"# DeepSeek EA 日志\n# version={self.version} source={self.source}\n")
                stream.write(line)
        except OSError:
            pass

    def log_exception(self, tag: str, exc: BaseException, now: float | None = None) -> None:
        self.log("ERROR", tag, f"error={type(exc).__name__}", now=now)


def _open_log(path: str, flags: int) -> int:
    return os.open(path, flags | getattr(os, "O_NOFOLLOW", 0), 0o600)


def _ea_log_text(ai_dir: Path, text: str) -> str:
    # Older terminal logs store the raw account only in their header.
    context = ""
    lines = []
    for line in text.splitlines(keepends=True):
        if line.startswith("# version=") and " account=" in line:
            header, account = line.rstrip().split(" account=", 1)
            if " io_dir=" not in header:
                channel, alias = log_scope(ai_dir, {"account_key": account})
                context = f"io_dir={channel} account={alias}"
                line = f"{header} {context}\n"
        if context and " | " in line and " | io_dir=" not in line:
            parts = line.split(" | ", 3)
            if len(parts) == 4:
                parts[-1] = context + " " + parts[-1]
                line = " | ".join(parts)
        lines.append(redact(line.rstrip("\r\n")) + ("\n" if line.endswith("\n") else ""))
    return "".join(lines)


def sync_ea_logs(ai_dirs: list[Path], log_dir: Path, day: str | None = None) -> bool:
    keep = day or local_day()
    log_dir = Path(log_dir)
    if not re.fullmatch(r"[0-9]{8}", keep):
        return False
    try:
        datetime.strptime(keep, "%Y%m%d")
        _log_directory(log_dir)
    except (ValueError, OSError):
        return False
    sources = []
    for index, ai_dir in enumerate(ai_dirs, start=1):
        src = Path(ai_dir) / "logs" / f"ea_{keep}.txt"
        try:
            if not _linked(src.parent) and src.is_file() and not _linked(src):
                _private(src.parent)
                _private(src)
                text = src.read_text(encoding="utf-8", errors="replace")
                if text.strip():
                    sources.append((index, _ea_log_text(ai_dir, text)))
        except OSError:
            continue
    if not sources:
        return False
    if len(sources) == 1:
        combined = sources[0][1]
    else:
        parts = []
        for index, text in sources:
            parts.append(f"=== channel {index} ===\n")
            parts.append(text)
            if not text.endswith("\n"):
                parts.append("\n")
        combined = "".join(parts)
    target = log_dir / f"ea_{keep}.txt"
    try:
        if target.exists():
            _private(target)
            if target.read_text(encoding="utf-8", errors="replace") == combined:
                return False
        stream = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=log_dir, delete=False)
        temp = Path(stream.name)
        try:
            with stream:
                stream.write(combined)
            _private(temp)
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
        _cleanup_dir(log_dir, keep)
        return True
    except OSError:
        return False
