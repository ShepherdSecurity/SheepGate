"""The Docker deploy files stay consistent with each other."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "deploy" / "docker"


def names(path):
    return {m.group(1) for m in re.finditer(r"^([A-Z][A-Z0-9_]*)=", path.read_text(), re.M)}


def test_compose_matches_the_spec():
    c = (D / "docker-compose.yml").read_text()
    for s in ("name: sheepgate", "container_name: sheepgate", "restart: unless-stopped", '"127.0.0.1:8092:8000"', "sheepgate.env", "data:/data", "/health", "host.docker.internal"):
        assert s in c
    assert "cloudflared" not in c.replace("No cloudflared", "")


def test_env_example_lists_every_setting_and_is_blank():
    n = names(D / "sheepgate.env.example")
    assert {"GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "ALLOWED_EMAILS", "SESSION_SECRET", "GITHUB_TOKEN", "SYNC_SECONDS"} <= n
    assert names(ROOT / ".env.example") <= n
    for line in (D / "sheepgate.env.example").read_text().splitlines():
        if line.startswith(("GOOGLE_", "SESSION_SECRET", "GITHUB_TOKEN")):
            assert line.endswith("="), "no secrets in the example"


def test_env_files_are_gitignored():
    ignore = (ROOT / ".gitignore").read_text().splitlines()
    assert "*.env" in ignore and "!*.env.example" in ignore


def test_updater_tests_before_swapping_and_blank_token_means_no_update():
    e = (D / "entrypoint.sh").read_text()
    assert '[ -z "$GITHUB_TOKEN" ]' in e and "pytest" in e and "keeping the running version" in e


def test_readme_steps():
    r = (D / "README.md").read_text()
    for s in ("docker compose up -d --build", "Rollback", "Self-update", "Contents: Read-only", "Authorized JavaScript origins", "localhost:8092"):
        assert s in r
