#!/usr/bin/env bash
# Starts and stops one throwaway erelong server for the browser journeys (ADR-021).
#
#   server.sh start <local|image> <dir> <port> [image-tag]
#   server.sh stop  <dir>
#   server.sh stop-all <root>        stops every server started under <root>
#
# `start` waits for /healthz, reads the one-time setup code out of the server's log, and writes
# <dir>/env with E2E_BASE_URL and E2E_SETUP_CODE. One household per server, one setup code per
# household, so each journey gets its own server. Servers are found by pid file or container
# name file, never by pattern (docs/rules/tool-traps.md).
#   local: `uv run erelong serve` from backend/, serving ../web/build (build the web app first)
#   image: `docker run` of the given image tag
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/.." && pwd)"

# Every switch the journeys need; the same list in both modes.
FEATURES="boards,cards,trips,offline,install,appearance"

# docker, or `sg docker -c` in a session started before the user joined the docker group.
docker_cmd() {
	if docker info >/dev/null 2>&1; then docker "$@"; else sg docker -c "docker $(printf '%q ' "$@")"; fi
}

start() {
	local mode=$1 dir=$2 port=$3 tag=${4:-}
	mkdir -p "$dir"
	local log="$dir/server.log"
	: >"$log"
	case "$mode" in
	local)
		[ -f "$root/web/build/index.html" ] || { echo "web/build is missing: run 'npm run build' in web/ first" >&2; exit 2; }
		mkdir -p "$dir/data"
		# setsid: the server leads its own process group, so stop can end uv and the server together.
		(
			cd "$root/backend"
			ERELONG_DATA_DIR="$dir/data" ERELONG_WEB_DIR="$root/web/build" ERELONG_COOKIE_SECURE=false \
				ERELONG_FEATURES="$FEATURES" PYTHONUNBUFFERED=1 \
				setsid uv run erelong serve --host 127.0.0.1 --port "$port" >"$log" 2>&1 &
			echo $! >"$dir/pid"
		)
		;;
	image)
		[ -n "$tag" ] || { echo "image mode needs an image tag" >&2; exit 2; }
		local name="erelong-e2e-$$-$port"
		echo "$name" >"$dir/container"
		docker_cmd run -d --name "$name" -p "127.0.0.1:$port:8000" \
			-e ERELONG_COOKIE_SECURE=false -e ERELONG_FEATURES="$FEATURES" "$tag" >"$dir/container.id"
		;;
	*)
		echo "mode must be local or image" >&2
		exit 2
		;;
	esac

	local base="http://127.0.0.1:$port" code="" i
	for i in $(seq 1 120); do
		if [ "$mode" = image ]; then docker_cmd logs "$(cat "$dir/container")" >"$log" 2>&1 || true; fi
		if curl -fsS "$base/healthz" >/dev/null 2>&1; then
			code=$(grep -Eo 'setup code: [A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}' "$log" | head -1 | sed 's/.*: //' || true)
			[ -n "$code" ] && break
		fi
		sleep 0.5
	done
	if [ -z "$code" ]; then
		echo "the server did not come up with a setup code in 60 s; its log:" >&2
		tail -30 "$log" >&2
		stop "$dir"
		exit 1
	fi
	printf 'E2E_BASE_URL=%s\nE2E_SETUP_CODE=%s\n' "$base" "$code" >"$dir/env"
}

stop() {
	local dir=$1
	if [ -f "$dir/pid" ]; then
		local pid
		pid=$(cat "$dir/pid")
		kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
		rm -f "$dir/pid"
	fi
	if [ -f "$dir/container" ]; then
		docker_cmd logs "$(cat "$dir/container")" >"$dir/server.log" 2>&1 || true
		docker_cmd rm -f -v "$(cat "$dir/container")" >/dev/null 2>&1 || true
		rm -f "$dir/container"
	fi
}

case "${1:-}" in
start) shift; start "$@" ;;
stop) stop "$2" ;;
stop-all)
	for d in "$2"/*/; do [ -d "$d" ] && stop "${d%/}"; done
	exit 0
	;;
*) echo "usage: server.sh start <local|image> <dir> <port> [tag] | stop <dir> | stop-all <root>" >&2; exit 2 ;;
esac
