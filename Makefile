# Run this checkout of erelong on this machine, with made-up data only (AGENTS.md P9, bbq Q11).
# Never run it against the family's real data: everything it keeps is under .dev/, which git ignores.
#
#   make run        build the web app if it is out of date, then run the server in the front (Ctrl-C stops it).
#                   The data in .dev/data stays between runs. The first run prints a setup code in its log.
#   make demo       start from nothing: delete .dev, start the server in the background, fill it with the
#                   made-up household (Robin and the others), and say how to sign in.
#   make stop       stop the server that `make demo` started.
#   make reset      stop it and delete .dev.
#   make check      the same checks CI runs (about six minutes).
#   make build      build the web app now.
#
# Settings (put them after the word: `make demo PORT=8100`):
#   PORT       the port, default 8000
#   FEATURES   the switches that are on, default every switch the server knows (backend/src/erelong/features.py)

SHELL := bash
.DEFAULT_GOAL := help

PORT ?= 8000
HOST ?= 0.0.0.0
DEV := $(abspath .dev)
FEATURES ?= $(shell cd backend && uv run python -c "from erelong.features import KNOWN; print(','.join(KNOWN))")

# The server reads these; anything else from the shell that could point it at real data is removed.
SERVER_ENV = env -u DATABASE_URL -u ERELONG_DOMAIN -u ERELONG_ALLOWED_HOSTS -u ERELONG_NEW_SETUP_CODE \
	ERELONG_DATA_DIR=$(DEV)/data ERELONG_WEB_DIR=$(abspath web/build) ERELONG_COOKIE_SECURE=false \
	ERELONG_FEATURES=$(FEATURES) PYTHONUNBUFFERED=1

WEB_SOURCES := $(shell find web/src web/static -type f 2>/dev/null) web/package.json web/package-lock.json \
	$(wildcard web/svelte.config.js web/vite.config.ts)

.PHONY: help build run demo stop reset check

help:
	@sed -n '2,/^$$/p' Makefile | sed 's/^# \{0,1\}//'

web/build/index.html: $(WEB_SOURCES)
	cd web && { [ -d node_modules ] || npm ci; } && npm run build

build: web/build/index.html

run: web/build/index.html
	@mkdir -p $(DEV)/data
	@echo "erelong on http://$$(hostname):$(PORT)  (data in $(DEV)/data; switches: $(FEATURES))"
	@echo "The setup code, the first time, is in the line below that says 'setup code'."
	cd backend && exec $(SERVER_ENV) uv run erelong serve --host $(HOST) --port $(PORT)

demo: web/build/index.html
	@$(MAKE) --no-print-directory reset
	@mkdir -p $(DEV)/data
	@cd backend && { $(SERVER_ENV) setsid uv run erelong serve --host $(HOST) --port $(PORT) \
		>$(DEV)/server.log 2>&1 & echo $$! >$(DEV)/pid; }
	@code=""; for i in $$(seq 1 120); do \
		if curl -fsS http://127.0.0.1:$(PORT)/healthz >/dev/null 2>&1; then \
			code=$$(grep -Eo 'setup code: [A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}' $(DEV)/server.log | head -1 | sed 's/.*: //' || true); \
			[ -n "$$code" ] && break; \
		fi; sleep 0.5; \
	done; \
	if [ -z "$$code" ]; then echo "The server did not come up with a setup code in 60 s. Its log:"; tail -30 $(DEV)/server.log; \
		$(MAKE) --no-print-directory stop; exit 1; fi; \
	cd backend && uv run python scripts/demo_seed.py --code "$$code" --base http://127.0.0.1:$(PORT)
	@echo "Open http://$$(hostname):$(PORT) . Log: $(DEV)/server.log . Stop it with: make stop"

stop:
	@if [ -f $(DEV)/pid ]; then \
		pid=$$(cat $(DEV)/pid); kill -TERM -- "-$$pid" 2>/dev/null || kill -TERM "$$pid" 2>/dev/null || true; \
		rm -f $(DEV)/pid; echo "stopped"; \
	else echo "no server started by make demo"; fi

reset: stop
	rm -rf $(DEV)

check:
	scripts/check
