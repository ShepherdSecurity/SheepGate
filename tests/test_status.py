import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from logic import status as st  # noqa: E402

T = 1766000000.0


def run(results, body=None):
    s = st.new_state()
    for i, ok in enumerate(results):
        s = st.record_result(s, ok, body or {}, T + 60 * i)
    return s


def test_health_with_version_is_running_with_version():
    s = run([True], {"status": "ok", "version": "0.9.3", "updatedAt": "2026-12-18T15:00:00Z"})
    assert st.state_of(s) == "running"
    assert st.version_line(s, True) == "v0.9.3 · updated Dec 18"


def test_two_misses_in_a_row_is_not_reachable_with_last_seen():
    s = run([True, False, False])
    assert st.state_of(s) == "down"
    assert s["last_seen"] == T
    assert st.clock(s["last_seen"]) == st.clock(T)


def test_one_miss_is_still_running():
    assert st.state_of(run([True, False])) == "running"


def test_a_miss_then_an_answer_resets_the_count():
    assert st.state_of(run([True, False, True, False])) == "running"


def test_never_answered_is_checking_then_down():
    assert st.state_of(run([False])) == "checking"
    assert st.state_of(run([False, False])) == "down"


def test_health_without_version_says_version_unknown():
    s = run([True], {"status": "ok"})
    assert st.version_line(s, True) == "version unknown"


def test_updater_commit_is_the_version_and_down_says_last_known():
    s = run([True], {"ok": True, "version": None, "updater": {"commit": "a1b2c3d4e5f6", "checkedAt": "2026-12-19T10:00:00Z"}})
    assert s["version"] == "a1b2c3d"
    assert st.version_line(s, False).startswith("last known a1b2c3d")


def test_version_date_falls_back_to_first_seen_when_page_gives_none():
    s = run([True], {"version": "1.2.0"})
    assert st.version_line(s, True) == f"v1.2.0 · updated {st.short_date(T)}"


def test_version_change_restarts_since():
    s = st.record_result(run([True], {"version": "1.0.0"}), True, {"version": "1.1.0"}, T + 999)
    assert s["version"] == "1.1.0" and s["version_since"] == T + 999


def test_summary_counts_and_hint():
    sm = st.summary([{"name": "A", "state": "running"}, {"name": "B", "state": "down"}, {"name": "C", "state": "running"}, {"name": "D", "state": "running"}])
    assert sm["text"] == "3 of 4 running" and sm["down"] == ["B"]
    assert "B isn't answering" in sm["hint"] and "Docker Desktop" in sm["hint"]
    assert st.summary([{"name": "A", "state": "running"}])["hint"] == ""


def test_greeting_by_hour_and_ago():
    assert st.greeting(8, "Bruce") == "Good morning, Bruce"
    assert st.greeting(13, "Bruce") == "Good afternoon, Bruce"
    assert st.greeting(20, "") == "Good evening"
    assert st.ago(T + 30, T) == "just now" and st.ago(T + 60, T) == "1 min ago" and st.ago(T, None) == "not yet"
