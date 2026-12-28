# CLAUDE.md: SheepGate (launcher)

Shepherd Security's launcher page: one place, sheepgate.fd-fantasy.com, with a tile for every Sheep app (SheepLedger, SheepBook, SheepFold, SheepImages, SheepShed) showing whether it's running and which version, and a link to open it. Python + FastAPI, `pytest`, Docker on MainServer like SheepFold's `deploy/docker` (self-updates from `main`; it holds no client data).

## Source of truth
- The Shepherd Security vault (`C:\Obsidian\Shepherd Security`) holds the spec: `Roadmap/Coding Queue.md`, the lines ending `→ SheepGate`. If this repo and the vault disagree, the vault wins. Design decisions are Bruce's: draft options, never decide.
- Code to-dos live only in that Coding Queue. The Clerk turns them into Issues here.

## Rules
- **Never commit secrets**: no `.env`, Google tokens, session secrets or keys. `.env.example` lists names only. Keys live in Keeper.
- SheepGate is only a launcher. Each app keeps its own Google sign-in; never share a cookie across `.fd-fantasy.com`.
- `pytest` must run every test with no network (fakes for Google and for the apps' health pages).
- `test_seed.py` at the root only keeps the first `main` green. PR 1 moves tests into `tests/` and deletes it.

## Git (Workshop)
- **GitHub Issues are the starting point for all code work.** If someone asks for code that has no Issue, add it to the vault's Coding Queue first (ending `→ SheepGate`) and say so.
- Minions never push to `main`. Push finished work to `claude/test/<N>-<slug>` with `Closes #N` (or `Part of #N`) in the last commit message; the Test Bench runs `pytest` and commits green branches into `main`.
- Plain-English commit messages.

## Unfinished work: flag it for the Workshop
A Shepherd OS Workshop worker may work on this repo overnight. It skips anything listed as in progress, so **before ending any session with unfinished work** (Bruce's or Claude's):
- Add or update a row in `C:\Obsidian\FD AI System\In Progress.md`: date, who, project (**SheepGate**), task, branch, the **files or folders being changed** (folders are fine and safer), and the next step.
- Push the branch to `origin` if it has commits, so the Workshop can see its changed files too.
- When the work is merged or dropped, remove the row.
- If the vault isn't reachable from the session, end the reply with an "In Progress update needed" line for Bruce.
