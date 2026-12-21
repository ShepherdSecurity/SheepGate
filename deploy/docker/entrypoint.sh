#!/bin/sh
# Runs SheepGate and keeps it on GitHub main. With GITHUB_TOKEN set (read-only, SheepGate repo only), every SYNC_SECONDS
# it checks the branch; when it has moved it clones it into a spare folder, installs and runs the tests there, and only
# then swaps it in and restarts the server. A failed check leaves the running version alone. No token = runs the image's code.
# SheepGate holds no client data, which is why it may update itself.
REPO_URL="https://github.com/ShepherdSecurity/SheepGate.git"
EVERY="${SYNC_SECONDS:-300}"
BRANCH="${SYNC_BRANCH:-main}"
APP=/srv/current
NEXT=/srv/next
CRED='!f(){ echo username=x-access-token; echo "password=$GITHUB_TOKEN"; }; f'
cd / || exit 1   # never stand in $APP: the swap deletes it

git_auth() { git -c credential.helper="$CRED" "$@"; }
mask() { tr '\n' ' ' | sed "s|${GITHUB_TOKEN:-@@none@@}|***|g"; }

start() { (cd "$APP" && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000) & SERVER=$!; }
trap 'kill $SERVER 2>/dev/null; wait $SERVER; exit 0' TERM INT

start
if [ -z "$GITHUB_TOKEN" ]; then
  echo "$(date) no GITHUB_TOKEN: running the version in the image, no auto-update"
  wait $SERVER; exit $?
fi

RUNNING=""
while true; do
  sleep "$EVERY" & wait $!
  kill -0 $SERVER 2>/dev/null || { echo "$(date) server stopped, exiting so Docker restarts it"; exit 1; }
  OUT="$(git_auth ls-remote "$REPO_URL" "refs/heads/$BRANCH" 2>&1)" || { echo "$(date) could not reach GitHub: $(printf '%s' "$OUT" | mask)"; continue; }
  NEW="$(printf '%s\n' "$OUT" | cut -f1 | head -n1)"
  [ -n "$NEW" ] && [ "$NEW" != "$RUNNING" ] || continue
  echo "$(date) $BRANCH is $NEW, building"
  rm -rf "$NEXT"
  if git_auth clone -q --depth 1 --branch "$BRANCH" "$REPO_URL" "$NEXT" 2>&1 | mask && (cd "$NEXT" && pip install -q --no-cache-dir -r requirements-dev.txt && python -m pytest -q); then
    kill $SERVER; wait $SERVER
    rm -rf /srv/old && mv "$APP" /srv/old && mv "$NEXT" "$APP" && rm -rf /srv/old
    start
    echo "$(date) now running $NEW"
  else
    echo "$(date) update checks failed, keeping the running version"
    rm -rf "$NEXT"
  fi
  RUNNING="$NEW"   # don't retry the same broken commit; the next push tries again
done
