# SheepGate

Shepherd Security's launcher: sign in once with Google at sheepgate.fd-fantasy.com and see every Sheep app (SheepLedger, SheepBook, SheepFold, SheepImages, SheepShed) with its status and version, one tap to open each. Python + FastAPI in Docker on MainServer.

Spec: Shepherd Security vault, `Roadmap/Coding Queue.md`, lines ending `→ SheepGate`.

## Layout
`app/` (FastAPI: sign-in, checker, page), `logic/` (pure rules: sign-in cookie, status, wording), `apps.json` (the app list), `templates/`, `static/` (manifest, icons), `deploy/docker/` (Compose + README for MainServer), `tests/` (`pytest`, no network). Run the tests: `pip install -r requirements-dev.txt && python -m pytest`.
