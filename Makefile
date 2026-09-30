# Brave Like Me — grant capture database
#
# Local target is the Postgres.app server already running on 127.0.0.1:5432
# (PostgreSQL 18, which is the same major version Railway runs). db-up/db-down
# manage a scratch database on it rather than a container.
#
# No credentials live in this file. The Railway password is read from
# `railway variables` at runtime by scripts/with-railway-tunnel.sh.

PSQL        ?= psql
CREATEDB    ?= createdb
DROPDB      ?= dropdb
PGHOST      ?= 127.0.0.1
PGPORT      ?= 5432
LOCAL_DB    ?= blm_grant_capture_local
MIGRATION   := db/migrations/001_grants_capture.sql
VERIFY      := db/verify.sql
SMOKE       := db/test_schema.sql
TUNNEL      := scripts/with-railway-tunnel.sh
TUNNEL_PORT ?= 55432

# `make db-verify` checks local; `make db-verify TARGET=railway` checks Railway.
TARGET      ?= local

LOCAL_PSQL  := $(PSQL) -h $(PGHOST) -p $(PGPORT) -d $(LOCAL_DB) -v ON_ERROR_STOP=1

.PHONY: help db-up db-down db-reset db-load-local db-load-railway db-verify db-test tunnel

help:
	@echo "db-up             create the local scratch database ($(LOCAL_DB))"
	@echo "db-down           drop the local scratch database"
	@echo "db-reset          drop, recreate, and reload the local database"
	@echo "db-load-local     apply $(MIGRATION) to the local database"
	@echo "db-load-railway   apply $(MIGRATION) to Railway over an SSH tunnel"
	@echo "db-verify         run $(VERIFY) against local (TARGET=railway for Railway)"
	@echo "db-test           run $(SMOKE) against local (rolled back, leaves no data)"
	@echo "tunnel            hold an SSH tunnel to Railway open on 127.0.0.1:$(TUNNEL_PORT) (Ctrl+C to close)"

db-up:
	@if $(PSQL) -h $(PGHOST) -p $(PGPORT) -d postgres -tAc \
	      "SELECT 1 FROM pg_database WHERE datname='$(LOCAL_DB)'" | grep -q 1; then \
	    echo "database $(LOCAL_DB) already exists"; \
	else \
	    $(CREATEDB) -h $(PGHOST) -p $(PGPORT) $(LOCAL_DB) && echo "created $(LOCAL_DB)"; \
	fi

db-down:
	$(DROPDB) -h $(PGHOST) -p $(PGPORT) --if-exists $(LOCAL_DB)
	@echo "dropped $(LOCAL_DB)"

# Sequenced explicitly: these targets must not run in parallel under `make -j`.
db-reset:
	@$(MAKE) db-down
	@$(MAKE) db-up
	@$(MAKE) db-load-local

db-load-local:
	$(LOCAL_PSQL) --single-transaction -f $(MIGRATION)

db-load-railway:
	@$(TUNNEL) $(MIGRATION)

db-verify:
ifeq ($(TARGET),railway)
	@$(TUNNEL) $(VERIFY)
else
	@$(LOCAL_PSQL) -f $(VERIFY)
endif

# Local only: the smoke test rolls back, but there is no reason to write to prod.
db-test:
	@$(LOCAL_PSQL) -f $(SMOKE)

# Foreground SSH tunnel for GUI clients (DBeaver etc.). Fixed port so saved
# connections keep working; see docs/dbeaver.md. Railway prints the connection
# URL, password included, to this terminal only.
tunnel:
	railway connect Postgres --tunnel-only --port $(TUNNEL_PORT)
