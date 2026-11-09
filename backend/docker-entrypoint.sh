#!/bin/sh
set -e

if [ -n "$GOOGLE_SERVICE_ACCOUNT_JSON" ]; then
    mkdir -p /app/keys
    printf '%s' "$GOOGLE_SERVICE_ACCOUNT_JSON" > /app/keys/service-account.json
    chmod 600 /app/keys/service-account.json
fi

exec "$@"
