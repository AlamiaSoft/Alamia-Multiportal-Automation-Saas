#!/usr/bin/env sh
set -eu

mkdir -p storage/framework/cache storage/framework/sessions storage/framework/views storage/logs bootstrap/cache

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  i=0
  until php artisan migrate --force; do
    i=$((i + 1))
    if [ "$i" -ge 15 ]; then
      echo "Database migration failed after $i attempts." >&2
      exit 1
    fi
    echo "Waiting for database ($i/15)..."
    sleep 2
  done

  if [ -n "${ALAMIA_DOMAINS_PATH:-}" ] && [ -d "${ALAMIA_DOMAINS_PATH}" ]; then
    php artisan alamia:sync-playbooks || true
  fi
fi

php artisan storage:link || true
php artisan optimize

exec "$@"
