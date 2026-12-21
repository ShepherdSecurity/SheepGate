"""Pure rules for the tiles: what a health answer means, when an app counts as down, the words on the page.

No network, no FastAPI. The checker (app/checker.py) feeds results in; the page reads views out.
"""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Chicago")
MISSES_TO_DOWN = 2  # one missed check is still "Running"; two in a row is "Not reachable"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _dig(body, *path):
    for p in path:
        if not isinstance(body, dict):
            return None
        body = body.get(p)
    return body


def parse_health(body) -> tuple:
    """(version, date) from whatever an app's health page reports; "" for what it doesn't say.

    Version: `version`, else `data.version`, else the self-updater's running commit (first 7 characters).
    Date: `updatedAt` / `updated` / `commitDate`, top level or under `updater`.
    """
    version = ""
    for path in (("version",), ("data", "version"), ("updater", "version")):
        v = _dig(body, *path)
        if isinstance(v, (str, int, float)) and str(v).strip():
            version = str(v).strip()
            break
    if not version:
        c = _dig(body, "updater", "commit")
        if isinstance(c, str) and c.strip():
            version = c.strip()[:7]
    date = ""
    for key in ("updatedAt", "updated", "commitDate"):
        for path in ((key,), ("updater", key)):
            v = _dig(body, *path)
            if isinstance(v, str) and v.strip():
                date = v.strip()
                break
        if date:
            break
    return version, date


def new_state() -> dict:
    return {"misses": 0, "last_seen": None, "version": "", "version_date": "", "version_since": None, "checked": None}


def record_result(prev: dict, ok: bool, body, now: float) -> dict:
    """Fold one check into an app's state. A failed check keeps the last known version and last-seen time."""
    s = dict(prev or new_state())
    s["checked"] = now
    if not ok:
        s["misses"] = s.get("misses", 0) + 1
        return s
    s["misses"] = 0
    s["last_seen"] = now
    version, date = parse_health(body)
    if version != s.get("version"):
        s["version"], s["version_since"] = version, now
    s["version_date"] = date
    return s


def state_of(s: dict) -> str:
    """'running', 'down' or 'checking' (nothing answered yet and fewer than two misses)."""
    if s.get("misses", 0) >= MISSES_TO_DOWN:
        return "down"
    return "running" if s.get("last_seen") is not None else "checking"


def short_date(value) -> str:
    """'2026-12-18T10:00:00Z', or epoch seconds -> 'Dec 18' (Central time). '' if unreadable."""
    try:
        if isinstance(value, (int, float)):
            d = datetime.fromtimestamp(value, TZ)
        else:
            d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            d = d.astimezone(TZ) if d.tzinfo else d
        return f"{MONTHS[d.month - 1]} {d.day}"
    except (ValueError, TypeError, OverflowError, OSError):
        return ""


def clock(ts) -> str:
    """24-hour Central time, e.g. '16:12'."""
    return datetime.fromtimestamp(ts, TZ).strftime("%H:%M")


def ago(now: float, then) -> str:
    if then is None:
        return "not yet"
    m = int(max(0, now - then) // 60)
    if m < 1:
        return "just now"
    if m < 60:
        return f"{m} min ago"
    h = m // 60
    return f"{h} hr ago" if h < 48 else f"{h // 24} days ago"


def version_line(s: dict, running: bool) -> str:
    """'v0.9.3 · updated Dec 18', 'a1b2c3d · updated Dec 18', or 'version unknown'. 'last known ...' when down."""
    v = s.get("version") or ""
    if not v:
        return "version unknown"
    label = "v" + v if re.fullmatch(r"\d+(\.\d+)+", v) else v  # 0.9.3 -> v0.9.3; a commit hash stays as is
    date = short_date(s["version_date"]) if s.get("version_date") else ""
    if not date and s.get("version_since"):
        date = short_date(s["version_since"])  # health page gave no date: the day we first saw this version
    text = f"{label} · updated {date}" if date else label
    return text if running else f"last known {text}"


def greeting(hour: int, name: str) -> str:
    part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    return f"Good {part}, {name}" if name else f"Good {part}"


def summary(apps: list) -> dict:
    """apps: [{"name","state"}] -> counts and the hint line for the status bar."""
    total = len(apps)
    running = sum(1 for a in apps if a["state"] == "running")
    down = [a["name"] for a in apps if a["state"] == "down"]
    hint = ""
    if down:
        hint = f"{' and '.join(down) if len(down) < 3 else ', '.join(down)} {'isn' if len(down) == 1 else 'aren'}'t answering. Check Docker Desktop."
    return {"running": running, "total": total, "down": down, "text": f"{running} of {total} running", "hint": hint}
