"""Checks every app's health page once a minute, from the server (never the browser), and remembers the results."""
import asyncio
import json
import os
import time
from pathlib import Path

import httpx

from logic import status as st

INTERVAL = 60


async def fetch_health(url: str):
    """(ok, body). ok = HTTP 2xx. body = parsed JSON, else {} (SheepBook answers plain text)."""
    async with httpx.AsyncClient(timeout=5) as c:
        r = await c.get(url)
    if not r.is_success:
        return False, {}
    try:
        return True, r.json()
    except ValueError:
        return True, {}


class Checker:
    def __init__(self, apps, fetch=fetch_health, state_file=None, clock=time.time):
        self.apps, self.fetch, self.clock = apps, fetch, clock
        self.state_file = Path(state_file) if state_file else None
        self.state = {a["key"]: st.new_state() for a in apps}
        if self.state_file and self.state_file.exists():
            try:
                saved = json.loads(self.state_file.read_text())
                for k in self.state:
                    if isinstance(saved.get(k), dict):
                        self.state[k].update(saved[k])
                        self.state[k]["misses"] = 0 if self.state[k].get("last_seen") else self.state[k].get("misses", 0)
            except (OSError, ValueError):
                pass

    async def check_one(self, app):
        try:
            ok, body = await self.fetch(app["health_url"])
        except Exception:  # timeout, refused, DNS: all just "no answer"
            ok, body = False, {}
        self.state[app["key"]] = st.record_result(self.state[app["key"]], ok, body, self.clock())

    async def check_all(self):
        await asyncio.gather(*(self.check_one(a) for a in self.apps))
        self._save()

    def _save(self):
        if not self.state_file:
            return
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state))
            tmp.replace(self.state_file)
        except OSError:
            pass  # the status page still works without the file

    async def run_forever(self):
        while True:
            await self.check_all()
            await asyncio.sleep(INTERVAL)

    def views(self) -> list:
        """One dict per app for the page: the app's settings plus state, badge and the words under the name."""
        now, out = self.clock(), []
        for a in self.apps:
            s = self.state[a["key"]]
            state = st.state_of(s)
            out.append({**a, "state": state, "version_line": st.version_line(s, state == "running"),
                        "last_seen": st.clock(s["last_seen"]) if s.get("last_seen") else "",
                        "checked_ago": st.ago(now, s.get("checked"))})
        return out

    def checked_ago(self) -> str:
        times = [s["checked"] for s in self.state.values() if s.get("checked")]
        return st.ago(self.clock(), max(times) if times else None)
