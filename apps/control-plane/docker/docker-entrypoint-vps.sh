#!/bin/sh
set -e

echo "Ensuring storage and cache directory permissions..."
mkdir -p /app/storage/app/public \
         /app/storage/framework/cache/data \
         /app/storage/framework/sessions \
         /app/storage/framework/views \
         /app/storage/logs \
         /app/bootstrap/cache

# Auto-generate and persist APP_KEY on the shared cp_storage volume if omitted
KEY_FILE="/app/storage/app/.app_key"
if [ -z "${APP_KEY:-}" ]; then
  if [ -s "${KEY_FILE}" ]; then
    APP_KEY="$(cat "${KEY_FILE}")"
  else
    echo "APP_KEY is empty. Auto-generating and persisting application key..."
    APP_KEY="base64:$(php -r 'echo base64_encode(random_bytes(32));')"
    printf '%s' "${APP_KEY}" > "${KEY_FILE}"
    chmod 600 "${KEY_FILE}" || true
  fi
  export APP_KEY
fi

if [ ! -L /app/public/storage ] && [ ! -d /app/public/storage ]; then
  echo "Linking public storage..."
  php artisan storage:link || true
fi

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "Waiting for database and running migrations..."
  RETRIES=15
  until php artisan migrate --force || [ "$RETRIES" -eq 0 ]; do
    echo "Waiting for database server ($RETRIES remaining)..."
    RETRIES=$((RETRIES - 1))
    sleep 3
  done

  if [ -n "${ALAMIA_DOMAINS_PATH:-}" ] && [ -d "${ALAMIA_DOMAINS_PATH}" ]; then
    php artisan alamia:sync-playbooks || true
  fi

  if [ "${RUN_SEEDERS:-auto}" = "true" ]; then
    echo "Running database seeders (forced)..."
    php artisan db:seed --force || true
  elif [ "${RUN_SEEDERS:-auto}" = "auto" ]; then
    if php -r 'require "/app/vendor/autoload.php"; $app = require "/app/bootstrap/app.php"; $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap(); exit((\Alamia\Core\Authorization\Models\SuperAdmin::count() === 0 || \Alamia\Core\Tenant\Models\Tenant::count() === 0) ? 0 : 1);'; then
      echo "Unseeded database detected — running initial database seeders..."
      php artisan db:seed --force || true
    fi
  fi
fi

php artisan optimize || true

# Re-apply ownership AFTER artisan CLI commands so php-fpm (application user) can write logs/cache/views
chown -R application:application /app/storage /app/bootstrap/cache
chmod -R 775 /app/storage /app/bootstrap/cache
[ -f "${KEY_FILE}" ] && chmod 600 "${KEY_FILE}" || true

if [ "$1" = "supervisord" ]; then
  exec /entrypoint supervisord
fi

exec "$@"
