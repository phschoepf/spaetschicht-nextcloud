#!/bin/sh
# Runs the script mounted at /app/main.<ext> (or /app/main) in one of two modes:
#   SCHEDULE set   -> cron mode: supercronic runs the script on that cron schedule
#   SCHEDULE unset -> server mode: the script is exec'd once and must keep running
# The script is executed directly, so it must be executable and bring its own
# shebang (e.g. `#!/usr/bin/env -S uv run --script`). This file knows no language.
set -eu

set -- /app/main /app/main.*
SCRIPT=""
for f in "$@"; do
    [ -f "$f" ] || continue
    [ -z "$SCRIPT" ] || { echo "entrypoint: more than one main script in /app" >&2; exit 1; }
    SCRIPT="$f"
done
[ -n "$SCRIPT" ] || { echo "entrypoint: no /app/main or /app/main.* found (is the script directory mounted?)" >&2; exit 1; }
[ -x "$SCRIPT" ] || { echo "entrypoint: $SCRIPT is not executable (chmod +x and commit)" >&2; exit 1; }

if [ -n "${SCHEDULE:-}" ]; then
    echo "${SCHEDULE} ${SCRIPT}" > /tmp/crontab
    echo "entrypoint: cron mode, running ${SCRIPT} on '${SCHEDULE}' (TZ=${TZ:-UTC})"
    exec supercronic -passthrough-logs /tmp/crontab
fi

echo "entrypoint: server mode, running ${SCRIPT}"
exec "$SCRIPT"
