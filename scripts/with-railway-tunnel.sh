#!/usr/bin/env bash
# Run a psql script against the Railway Postgres over an SSH tunnel.
#
#   scripts/with-railway-tunnel.sh db/migrations/001_grants_capture.sql
#
# Public Access stays OFF: `railway connect --tunnel-only` implies --ssh, so
# this never touches a public TCP proxy. The password is read from
# `railway variables` at runtime and only ever lives in the environment of the
# psql child process -- it is never written to a tracked file or echoed.
#
# `railway connect` blocks and prints the ephemeral local port on stdout, so we
# background it, capture the port, then tear the whole thing down on exit.

set -euo pipefail

SQL_FILE="${1:-}"
if [[ -z "$SQL_FILE" ]]; then
    echo "usage: $0 <path-to-sql-file> [extra psql args...]" >&2
    exit 2
fi
if [[ ! -f "$SQL_FILE" ]]; then
    echo "error: no such file: $SQL_FILE" >&2
    exit 2
fi
shift

SERVICE="${RAILWAY_PG_SERVICE:-Postgres}"
DB="${RAILWAY_PG_DB:-railway}"
USER_NAME="${RAILWAY_PG_USER:-postgres}"

TUNNEL_PID=""
# mktemp is mode 0600. This log contains the password in the connection URL
# that `railway connect` prints, so it stays in $TMPDIR and is removed on exit.
TUNNEL_LOG="$(mktemp -t blm_tunnel)"

# Print every descendant of a PID, deepest first.
descendants() {
    local child
    for child in $(pgrep -P "$1" 2>/dev/null); do
        descendants "$child"
        echo "$child"
    done
}

cleanup() {
    local rc=$?
    # When the CLI is installed via npm, `railway` is a node shim: $TUNNEL_PID
    # is node, the real CLI is its child, and ssh is a grandchild. Killing only
    # direct children orphans the ssh, which then holds the forwarded port open
    # indefinitely. So collect the whole tree before killing any of it (once a
    # parent dies its children reparent to PID 1 and can't be found this way).
    if [[ -n "$TUNNEL_PID" ]]; then
        local pids
        pids="$(descendants "$TUNNEL_PID") $TUNNEL_PID"
        # shellcheck disable=SC2086
        kill $pids 2>/dev/null || true
    fi
    # Backstop: anything still forwarding this run's port is ours.
    if [[ -n "${PORT:-}" ]]; then
        pkill -f -- "-L 127.0.0.1:${PORT:-}:" 2>/dev/null || true
    fi
    rm -f "$TUNNEL_LOG"
    return $rc
}
trap cleanup EXIT INT TERM

echo ">> opening SSH tunnel to Railway service '$SERVICE'..."
railway connect "$SERVICE" --tunnel-only >"$TUNNEL_LOG" 2>&1 &
TUNNEL_PID=$!

PORT=""
for _ in $(seq 1 60); do
    if ! kill -0 "$TUNNEL_PID" 2>/dev/null; then
        echo "error: tunnel process exited before it was ready:" >&2
        sed -E 's#(postgres(ql)?://[^:]+:)[^@]+@#\1<redacted>@#g; s/^([[:space:]]*Password:).*/\1 <redacted>/' \
            "$TUNNEL_LOG" >&2
        exit 1
    fi
    # `|| true` matters: under `set -e -o pipefail` a non-matching grep would
    # otherwise abort the script on the first poll, before the tunnel has
    # written anything to the log.
    PORT="$(grep -oE '127\.0\.0\.1:[0-9]+' "$TUNNEL_LOG" 2>/dev/null | head -1 | cut -d: -f2 || true)"
    [[ -n "$PORT" ]] && break
    sleep 1
done

if [[ -z "$PORT" ]]; then
    echo "error: tunnel did not report a local port within 60s" >&2
    exit 1
fi
echo ">> tunnel up on 127.0.0.1:$PORT (db=$DB user=$USER_NAME)"

PGPASSWORD="$(railway variables --service "$SERVICE" --kv 2>/dev/null \
              | grep '^PGPASSWORD=' | cut -d= -f2- || true)"
if [[ -z "$PGPASSWORD" ]]; then
    echo "error: could not read PGPASSWORD from 'railway variables'" >&2
    exit 1
fi
export PGPASSWORD

echo ">> running $SQL_FILE"
psql -h 127.0.0.1 -p "$PORT" -U "$USER_NAME" -d "$DB" \
     -v ON_ERROR_STOP=1 --single-transaction -f "$SQL_FILE" "$@"

echo ">> done; closing tunnel"
