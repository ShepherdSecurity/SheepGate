import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth import AuthSettings  # noqa: E402
from app.checker import Checker  # noqa: E402
from app.config import load_apps  # noqa: E402
from app.main import create_app  # noqa: E402
from logic import auth_rules as r  # noqa: E402

APPS = [{"key": k, "name": k.title(), "url": f"https://{k}.test", "health_url": f"http://{k}/health", "description": f"{k} desc", "icon": "book"} for k in ("a", "b", "c", "d")]
NOW = [1766000000.0]


def fake_fetch(answers):
    async def fetch(url):
        a = answers[url.split("//")[1].split("/")[0]]
        if isinstance(a, Exception):
            raise a
        return a
    return fetch


def build(tmp_path, answers, accounts=None):
    chk = Checker(APPS, fetch=fake_fetch(answers), state_file=tmp_path / "state.json", clock=lambda: NOW[0])
    s = AuthSettings(client_id="cid", allowed_emails=r.parse_allowed_emails("bruce@shepherdsecurity.mn"), session_secret="s3",
                     exchange=lambda code, _s: (accounts or {})[code])
    return TestClient(create_app(APPS, s, chk, background=False), base_url="https://testserver", follow_redirects=False), chk


def signed_in(c):
    c.cookies.set(r.SESSION_COOKIE, r.sign_session("bruce@shepherdsecurity.mn", "s3", name="Bruce"))


OK = (True, {"version": "0.9.3", "updatedAt": "2026-12-18T12:00:00Z"})


def test_page_shows_each_app_with_status_version_and_open_link(tmp_path):
    c, chk = build(tmp_path, {"a": OK, "b": (True, {"status": "ok"}), "c": OK, "d": OK})
    asyncio.run(chk.check_all())
    signed_in(c)
    html = c.get("/").text
    assert "Good " in html and ", Bruce" in html and "4 of 4 running" in html
    assert "v0.9.3 · updated Dec 18" in html and "version unknown" in html
    for k in "abcd":
        assert f'href="https://{k}.test"' in html
    assert html.count('class="tile running"') == 4


def test_app_that_times_out_twice_is_not_reachable_one_miss_is_running(tmp_path):
    answers = {"a": OK, "b": OK, "c": OK, "d": OK}
    c, chk = build(tmp_path, answers)
    asyncio.run(chk.check_all())
    answers["d"] = asyncio.TimeoutError()
    NOW[0] += 60
    asyncio.run(chk.check_all())
    signed_in(c)
    assert "4 of 4 running" in c.get("/").text  # one miss
    NOW[0] += 60
    asyncio.run(chk.check_all())
    html = c.get("/").text
    assert "3 of 4 running" in html and "Not reachable" in html and "Last seen" in html and "last known v0.9.3" in html
    assert "isn&#39;t answering" in html and "Check Docker Desktop" in html
    j = c.get("/api/status").json()
    assert j["summary"]["running"] == 3 and [a["state"] for a in j["apps"]][-1] == "down"


def test_state_survives_a_restart(tmp_path):
    c, chk = build(tmp_path, {k: OK for k in "abcd"})
    asyncio.run(chk.check_all())
    again = Checker(APPS, fetch=fake_fetch({}), state_file=tmp_path / "state.json", clock=lambda: NOW[0])
    assert again.state["a"]["version"] == "0.9.3"


def test_only_health_and_auth_are_open(tmp_path):
    c, _ = build(tmp_path, {})
    assert c.get("/health").status_code == 200
    assert c.get("/auth/login").status_code == 200
    assert c.get("/", headers={"accept": "text/html"}).headers["location"] == "/auth/login"
    assert c.get("/api/status").status_code == 401


def test_non_allowed_google_account_is_refused(tmp_path):
    acc = {"x": {"email": "x@shepherdsecurity.mn", "hd": "shepherdsecurity.mn", "name": "X"},
           "g": {"email": "bruce@gmail.com", "hd": "", "name": "B"},
           "ok": {"email": "bruce@shepherdsecurity.mn", "hd": "shepherdsecurity.mn", "name": "Bruce"}}
    c, _ = build(tmp_path, {}, acc)
    assert c.post("/auth/exchange", json={"code": "x"}, headers={"x-sg": "1"}).status_code == 403
    assert c.post("/auth/exchange", json={"code": "g"}, headers={"x-sg": "1"}).status_code == 403
    assert c.post("/auth/exchange", json={"code": "ok"}).status_code == 400  # no CSRF header
    good = c.post("/auth/exchange", json={"code": "ok"}, headers={"x-sg": "1"})
    assert good.status_code == 200
    flags = good.headers["set-cookie"].lower()
    assert "httponly" in flags and "secure" in flags and "samesite=lax" in flags and "max-age=15552000" in flags
    assert "Bruce" in c.get("/").text


def test_tampered_cookie_is_refused(tmp_path):
    c, _ = build(tmp_path, {})
    c.cookies.set(r.SESSION_COOKIE, r.sign_session("bruce@shepherdsecurity.mn", "wrong"))
    assert c.get("/api/status").status_code == 401


def test_phone_layout_is_one_column_and_pwa_bits_exist(tmp_path):
    c, _ = build(tmp_path, {})
    signed_in(c)
    html = c.get("/").text
    assert re.search(r"@media \(max-width:640px\)\{\.grid\{grid-template-columns:1fr\}", html)
    assert "grid-template-columns:1fr 1fr" in html and 'name="viewport"' in html
    assert 'rel="apple-touch-icon"' in html and 'rel="manifest"' in html
    assert "Luke 16:10" in html and "Shepherd Security &middot; SheepGate v" in html
    m = c.get("/manifest.webmanifest").json()
    assert m["display"] == "standalone" and {i["sizes"] for i in m["icons"]} == {"192x192", "512x512"}
    assert c.get("/apple-touch-icon.png").headers["content-type"] == "image/png"


def test_apps_file_is_valid_and_checked(tmp_path):
    apps = load_apps()
    assert [a["name"] for a in apps] == ["SheepLedger", "SheepBook", "SheepFold", "SheepImages", "SheepShed"]
    shed = apps[-1]
    assert ":8093/health" in shed["health_url"] and shed["url"] == "https://sheepshed.fd-fantasy.com"
    page = Path(__file__).resolve().parent.parent.joinpath("templates/index.html").read_text(encoding="utf-8")
    assert all(f"'{a['icon']}':" in page for a in apps)  # every app has its own icon
    assert any(":8096/" in a["health_url"] for a in apps) and any(":8090/" in a["health_url"] for a in apps)
    p = tmp_path / "bad.json"
    p.write_text('[{"key":"x","name":"X"}]')
    with pytest.raises(ValueError, match="missing"):
        load_apps(p)
    p.write_text(Path(__file__).resolve().parent.parent.joinpath("apps.json").read_text().replace("sheepbook", "sheepledger", 1))
    with pytest.raises(ValueError, match="duplicate"):
        load_apps(p)


def test_sign_in_page_keeps_continue_button_hidden_until_an_account_is_known(tmp_path):
    c, _ = build(tmp_path, {})
    html = c.get("/auth/login").text
    # The ".signin button{display:block}" rule beats the hidden attribute unless this overrides it.
    assert "[hidden]{display:none!important}" in html
    assert re.search(r'<button id="again"[^>]*\shidden></button>', html)
    assert [b for b in re.findall(r"<button[^>]*>", html) if not re.search(r"\shidden\b", b)] == ['<button id="go">']
    assert "if(known){const b=document.getElementById('again');b.hidden=false;" in html
