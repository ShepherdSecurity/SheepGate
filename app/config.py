"""The app list: a settings file, so a new Sheep app is one entry in apps.json."""
import json
import os
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "apps.json"
REQUIRED = ("key", "name", "url", "health_url", "description", "icon")


def load_apps(path=None) -> list:
    """Read the list; every entry needs name, url, health_url, description, icon (and a unique key)."""
    raw = json.loads(Path(path or os.environ.get("APPS_FILE") or DEFAULT).read_text(encoding="utf-8"))
    seen = set()
    for a in raw:
        missing = [k for k in REQUIRED if not str(a.get(k, "")).strip()]
        if missing:
            raise ValueError(f"apps.json: {a.get('name') or a.get('key') or 'an entry'} is missing {', '.join(missing)}")
        if a["key"] in seen:
            raise ValueError(f"apps.json: duplicate key {a['key']}")
        seen.add(a["key"])
    return raw
