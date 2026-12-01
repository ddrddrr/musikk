#!/usr/bin/env bash
# Takes the chapter 6 screenshots: starts a separate copy of the app with invented data,
# drives it with Playwright, and stops everything again, also when a step fails.
#
#   APP_DIR    the checkout whose app is shown (default: this repository)
#   OUT        the folder for the PNG files (default: text/diagrams/design)
#   SHOTS      only these shots, separated by spaces (default: all, see shots.js)
#
# Needs Docker, uv, Node with npm, Google Chrome, and `make setup-tools` in APP_DIR.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
APP_DIR="$(cd "${APP_DIR:-$REPO}" && pwd)"
OUT="${OUT:-$REPO/text/diagrams/design}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
BACKEND="$APP_DIR/src/backend/musikk"
FRONTEND="$APP_DIR/src/frontend/musikk"
TMP="${TMPDIR:-/tmp}"
WORK="$(mktemp -d "${TMP%/}/musikk-screens.XXXXXX")"
COMPOSE=(docker compose -f "$HERE/docker-compose.yml")

# These values replace those of the .env in APP_DIR, because python-decouple reads the environment first.
# Ports, database, Redis, and media are all separate from the dev setup.
export DJANGO_SETTINGS_MODULE=musikk.settings.local
export DEBUG=True
export DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
export DJANGO_PORT=8015
export VITE_PORT=5185
export FRONTEND_URL="http://localhost:$VITE_PORT"
export SECRET_KEY=screenshots-only-secret-key
export SQL_ENGINE=django.db.backends.postgresql
export POSTGRES_USER=screens POSTGRES_PASSWORD=screens POSTGRES_DB=screens
export POSTGRES_HOST=localhost POSTGRES_PORT=5445
export REDIS_PASSWORD=screens REDIS_HOST=localhost REDIS_PORT=6385 REDIS_DB=1
unset CELERY_BROKER_URL
export MEDIA_ROOT="$WORK/media" UPLOAD_TMP_DIR="$WORK/uploads"
export EMAIL_DELIVERY_BACKEND=django.core.mail.backends.console.EmailBackend
export ACCOUNT_EMAIL_VERIFICATION=none ACCOUNT_RATE_LIMITS=False SIGNUP_PASSWORD=
export MAILGUN_API_KEY= MAILGUN_SENDER_DOMAIN= MAILGUN_API_URL=

PIDS=()
cleanup() {
    local code=$?
    trap - EXIT INT TERM
    # each server runs in its own process group, so this also stops the processes that uv and npm started
    # the odd expansion keeps the old bash of macOS from failing on an empty list under set -u
    for pid in ${PIDS[@]+"${PIDS[@]}"}; do kill -TERM -- "-$pid" 2>/dev/null || true; done
    "${COMPOSE[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
    if [ "$code" -ne 0 ]; then
        echo "failed, the server logs are in $WORK" >&2
    else
        rm -rf "$WORK"
    fi
    exit "$code"
}
trap cleanup EXIT INT TERM

wait_for() {
    local url=$1 name=$2
    for _ in $(seq 1 60); do
        # any HTTP answer counts, also 401 or 404, because only the open port matters
        curl -s -o /dev/null "$url" && return 0
        sleep 1
    done
    echo "$name did not start within 60 seconds" >&2
    return 1
}

echo "starting Postgres and Redis"
"${COMPOSE[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
"${COMPOSE[@]}" up -d --quiet-pull > "$WORK/docker.log" 2>&1 || { cat "$WORK/docker.log" >&2; exit 1; }
# over TCP, because during its first setup Postgres runs a temporary server that only listens on a socket
ready=0
for _ in $(seq 1 30); do
    "${COMPOSE[@]}" exec -T database pg_isready -q -h localhost -U screens && { ready=1; break; }
    sleep 1
done
[ "$ready" -eq 1 ] || { echo "Postgres did not start within 30 seconds" >&2; exit 1; }

echo "filling the database"
uv run --directory "$BACKEND" python manage.py migrate > "$WORK/migrate.log" 2>&1 \
    || { tail -20 "$WORK/migrate.log" >&2; exit 1; }
uv run --directory "$BACKEND" python "$HERE/seed.py" seed "$WORK/ids.json" > "$WORK/seed.log" 2>&1 \
    || { tail -20 "$WORK/seed.log" >&2; exit 1; }

echo "starting the app"
# job control gives each background server its own process group, which cleanup() stops as a whole
set -m
(cd "$BACKEND" && exec uv run python manage.py runserver --noreload "$DJANGO_PORT") > "$WORK/backend.log" 2>&1 &
PIDS+=($!)
(cd "$FRONTEND" && exec npm run dev) > "$WORK/frontend.log" 2>&1 &
PIDS+=($!)
set +m
wait_for "http://localhost:$DJANGO_PORT/" "The backend"
wait_for "http://localhost:$VITE_PORT/" "The frontend"

if [ ! -d "$HERE/node_modules/playwright" ]; then
    echo "installing Playwright"
    npm --prefix "$HERE" install --no-audit --no-fund --silent
fi

echo "taking the screenshots into $OUT"
IDS_FILE="$WORK/ids.json" SHOTS_OUT="$OUT" BASE_URL="http://localhost:$VITE_PORT" \
    FRIENDS_CMD="uv run --directory '$BACKEND' python '$HERE/seed.py' friends_playing" \
    NOTIFICATIONS_CMD="uv run --directory '$BACKEND' python '$HERE/seed.py' notifications" \
    node "$HERE/shots.js" ${SHOTS:-}
