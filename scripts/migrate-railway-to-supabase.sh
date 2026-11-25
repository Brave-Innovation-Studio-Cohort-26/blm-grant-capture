#!/usr/bin/env bash
# Copy grant data (opportunities, requirements, documents) from the Railway
# Postgres into the Supabase project used by dashboard_2.
#
#   SUPABASE_DATABASE_URL='postgresql://grants_app.<ref>:<password>@<pooler-host>:6543/postgres?sslmode=require' \
#       scripts/migrate-railway-to-supabase.sh
#
# Use the same grants_app transaction-pooler URI you put in WORKER_DATABASE_URL.
#
# Alternatives:
#   RAILWAY_DATABASE_URL=<Railway DATABASE_PUBLIC_URL>  connect directly instead
#       of opening the Railway CLI SSH tunnel (requires temporary public networking).
#   DUMP_FILE_OUT=<path>  only dump Railway data to <path> (mode 0600) and print
#       source row counts; skip loading (SUPABASE_DATABASE_URL not needed).
# Read-only on Railway: it only runs pg_dump there. On Supabase it refuses to
# run unless the three tables are empty, and loads everything in one
# transaction, so a failure leaves Supabase unchanged.
#
# Requires: railway CLI (logged in, project linked), pg_dump/psql at least as
# new as the Railway Postgres server. Passwords are never printed or written to
# tracked files; the dump lives in a 0600 temp file removed on exit.

set -euo pipefail

DUMP_FILE_OUT="${DUMP_FILE_OUT:-}"
if [[ -z "$DUMP_FILE_OUT" ]]; then
    : "${SUPABASE_DATABASE_URL:?set SUPABASE_DATABASE_URL to the grants_app pooler URI (see header)}"
fi

SERVICE="${RAILWAY_PG_SERVICE:-Postgres}"
DB="${RAILWAY_PG_DB:-railway}"
USER_NAME="${RAILWAY_PG_USER:-postgres}"
TABLES=(grants.opportunities grants.requirements grants.documents)

# Strip URI passwords from process arguments; libpq receives them via PGPASSWORD.
safe_database_url() {
    DATABASE_URL="$1" python3 -c 'import os; from urllib.parse import urlsplit, urlunsplit; p=urlsplit(os.environ["DATABASE_URL"]); host=f"[{p.hostname}]" if ":" in p.hostname else p.hostname; netloc=f"{p.username}@{host}"+(f":{p.port}" if p.port else ""); print(urlunsplit((p.scheme,netloc,p.path,p.query,p.fragment)))'
}
database_url_password() {
    DATABASE_URL="$1" python3 -c 'import os; from urllib.parse import unquote, urlsplit; p=urlsplit(os.environ["DATABASE_URL"]); print(unquote(p.password or ""))'
}

TUNNEL_PID=""
PORT=""
TUNNEL_LOG="$(mktemp -t blm_tunnel.XXXXXX)"
DUMP_FILE="$(mktemp -t blm_dump.XXXXXX)"

descendants() {
    local child
    for child in $(pgrep -P "$1" 2>/dev/null); do
        descendants "$child"
        echo "$child"
    done
}

cleanup() {
    local rc=$?
    if [[ -n "$TUNNEL_PID" ]]; then
        local pids
        pids="$(descendants "$TUNNEL_PID") $TUNNEL_PID"
        # shellcheck disable=SC2086
        kill $pids 2>/dev/null || true
    fi
    if [[ -n "$PORT" ]]; then
        pkill -f -- "-L 127.0.0.1:${PORT}:" 2>/dev/null || true
    fi
    rm -f "$TUNNEL_LOG" "$DUMP_FILE"
    return $rc
}
trap cleanup EXIT INT TERM

count_rows() {  # $@ = psql connection args
    psql "$@" -X -At -v ON_ERROR_STOP=1 -c "
        select 'opportunities', count(*) from grants.opportunities
        union all select 'requirements', count(*) from grants.requirements
        union all select 'documents', count(*) from grants.documents
        order by 1"
}

if [[ -z "$DUMP_FILE_OUT" ]]; then
    echo ">> checking Supabase target is reachable and empty..."
    SUPABASE_SAFE_URL="$(safe_database_url "$SUPABASE_DATABASE_URL")"
    export PGPASSWORD="$(database_url_password "$SUPABASE_DATABASE_URL")"
    TARGET_BEFORE="$(count_rows "$SUPABASE_SAFE_URL")"
    if grep -qv '|0$' <<<"$TARGET_BEFORE"; then
        echo "error: Supabase grants tables are not empty; refusing to load:" >&2
        echo "$TARGET_BEFORE" >&2
        exit 1
    fi
fi

open_tunnel() {
echo ">> opening SSH tunnel to Railway service '$SERVICE'..."
railway connect "$SERVICE" --tunnel-only >"$TUNNEL_LOG" 2>&1 &
TUNNEL_PID=$!
for _ in $(seq 1 60); do
    if ! kill -0 "$TUNNEL_PID" 2>/dev/null; then
        echo "error: tunnel process exited before it was ready:" >&2
        sed -E 's#(postgres(ql)?://[^:]+:)[^@]+@#\1<redacted>@#g; s/^([[:space:]]*Password:).*/\1 <redacted>/' \
            "$TUNNEL_LOG" >&2
        exit 1
    fi
    PORT="$(grep -oE '127\.0\.0\.1:[0-9]+' "$TUNNEL_LOG" 2>/dev/null | head -1 | cut -d: -f2 || true)"
    [[ -n "$PORT" ]] && break
    sleep 1
done
[[ -n "$PORT" ]] || { echo "error: tunnel did not report a local port within 60s" >&2; exit 1; }

PGPASSWORD="$(railway variables --service "$SERVICE" --kv 2>/dev/null \
              | grep '^PGPASSWORD=' | cut -d= -f2- || true)"
[[ -n "$PGPASSWORD" ]] || { echo "error: could not read PGPASSWORD from 'railway variables'" >&2; exit 1; }
export PGPASSWORD
SOURCE=(-h 127.0.0.1 -p "$PORT" -U "$USER_NAME" -d "$DB")
}

if [[ -n "${RAILWAY_DATABASE_URL:-}" ]]; then
    echo ">> connecting to Railway directly via RAILWAY_DATABASE_URL"
    SOURCE=("$(safe_database_url "$RAILWAY_DATABASE_URL")")
    export PGPASSWORD="$(database_url_password "$RAILWAY_DATABASE_URL")"
else
    open_tunnel
fi

echo ">> Railway row counts:"
SOURCE_COUNTS="$(count_rows "${SOURCE[@]}")"
echo "$SOURCE_COUNTS"

echo ">> dumping data from Railway (read-only)..."
TABLE_ARGS=()
for t in "${TABLES[@]}"; do TABLE_ARGS+=(--table="$t"); done
# INSERTs (not COPY): COPY FROM is rejected for roles subject to RLS.
pg_dump "${SOURCE[@]}" --data-only --no-owner --no-privileges \
    --column-inserts --rows-per-insert=500 "${TABLE_ARGS[@]}" >"$DUMP_FILE"
if [[ -n "$DUMP_FILE_OUT" ]]; then
    (umask 077; cp "$DUMP_FILE" "$DUMP_FILE_OUT")
    echo ">> dump written to $DUMP_FILE_OUT ($(wc -c <"$DUMP_FILE_OUT") bytes); not loaded."
    exit 0
fi

echo ">> loading into Supabase in one transaction..."
export PGPASSWORD="$(database_url_password "$SUPABASE_DATABASE_URL")"
{
    # pg_dump sets row_security=off, which errors for a role without BYPASSRLS.
    # grants_app's RLS policy already allows these writes, so leave RLS on.
    grep -v '^SET row_security = off;$' "$DUMP_FILE"
    # Move identity sequences past the copied ids so new rows don't collide.
    cat <<'SQL'
SELECT setval('grants.opportunities_opportunity_id_seq', coalesce((SELECT max(opportunity_id) FROM grants.opportunities), 0) + 1, false);
SELECT setval('grants.requirements_id_seq', coalesce((SELECT max(id) FROM grants.requirements), 0) + 1, false);
SELECT setval('grants.documents_id_seq', coalesce((SELECT max(id) FROM grants.documents), 0) + 1, false);
SQL
    # Check expected counts before COMMIT; ON_ERROR_STOP rolls back on mismatch.
    while IFS='|' read -r table expected; do
        case "$table" in
            opportunities) qualified='grants.opportunities' ;;
            requirements) qualified='grants.requirements' ;;
            documents) qualified='grants.documents' ;;
            *) echo "error: unexpected source count row: $table" >&2; exit 1 ;;
        esac
        printf "DO \\\$\\$ BEGIN IF (SELECT count(*) FROM %s) <> %s THEN RAISE EXCEPTION 'row count mismatch for %s'; END IF; END \\\$\\$;\\n" "$qualified" "$expected" "$table"
    done <<< "$SOURCE_COUNTS"
} | psql "$SUPABASE_SAFE_URL" -X -q -v ON_ERROR_STOP=1 --single-transaction >/dev/null

echo ">> verified source and target row counts inside the import transaction"
echo ">> done: Railway data copied to Supabase. Railway was not modified."
