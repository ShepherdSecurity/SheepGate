# SheepGate in Docker (MainServer)

Runs the SheepGate launcher (https://sheepgate.fd-fantasy.com) as a Docker Compose stack on MainServer, **Docker Desktop, PowerShell**. Published as `127.0.0.1:8092`; the `MainServer` Cloudflare Tunnel reaches it at `localhost:8092`. No cloudflared in this stack. SheepGate only shows tiles: it holds no client data, and each app keeps its own Google sign-in.

- Container `sheepgate`, health check on `/health`. The server checks every app's health page once a minute through `host.docker.internal:<port>` (SheepFold 8090, SheepShed 8093, SheepImages 8095, SheepLedger 8096, SheepBook 8097). The list is `apps.json` in the repo root: a new Sheep app is one entry.
- Settings come from `deploy\docker\sheepgate.env` (never committed). `/data` (`state.json`: last seen and versions) is the named volume `sheepgate_data`.
- **Self-update:** with `GITHUB_TOKEN` set, the container checks GitHub `main` every `SYNC_SECONDS` (300), clones it into a spare folder, runs `pytest` there and swaps it in only if that passes. A failed check keeps the running version and logs why. Blank `GITHUB_TOKEN` = no updating.

## First time (one evening)
1. **Settings:** `copy deploy\docker\sheepgate.env.example deploy\docker\sheepgate.env`, then fill it in. Use SheepImages' Google client ID and secret (Keeper), `ALLOWED_EMAILS=bruce@shepherdsecurity.mn` (add helpers' addresses), and a long random `SESSION_SECRET` (`[Convert]::ToBase64String((1..32 | % { Get-Random -Max 256 }))`). For auto-update make a fine-grained GitHub token: SheepGate only, **Contents: Read-only**.
2. **Google Cloud:** add `https://sheepgate.fd-fantasy.com` to the OAuth web client's **Authorized JavaScript origins** (same project as SheepImages, Internal).
3. **Cloudflare:** on the `MainServer` tunnel add the public hostname `sheepgate.fd-fantasy.com` → `http://localhost:8092`.
4. **Start:**
   ```powershell
   cd "C:\Github Clones\SheepGate\deploy\docker"
   docker compose up -d --build
   ```
5. **Check:** `docker ps --filter name=sheepgate` says `healthy`; open https://sheepgate.fd-fantasy.com on your phone, sign in with Google, then use "Add to Home screen".

## Everyday
- Logs: `docker logs --tail 100 sheepgate`. Force an update check: `docker restart sheepgate`.
- A tile says **version unknown** when that app's health page doesn't report one (SheepBook's and SheepImages' don't yet; adding it to each app is its own Queue item).

## Rollback
`cd deploy\docker; docker compose down` (the volume stays). To pin a version, blank `GITHUB_TOKEN` and rebuild from the commit you want.
