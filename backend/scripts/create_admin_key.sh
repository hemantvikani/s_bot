#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR=$(dirname "$(realpath "$0")")
REPO_ROOT=$(realpath "$SCRIPT_DIR/../..")
ENV_FILE="$REPO_ROOT/.env"
KEY=${1:-}
if [ -z "$KEY" ]; then
  KEY=$(head -c 24 /dev/urandom | base64)
fi
if [ ! -f "$ENV_FILE" ]; then
  echo "# Environment variables for SPSD_Bot" > "$ENV_FILE"
fi
if grep -q '^ADMIN_API_KEY=' "$ENV_FILE"; then
  sed -i.bak "s|^ADMIN_API_KEY=.*|ADMIN_API_KEY=$KEY|" "$ENV_FILE"
else
  echo "ADMIN_API_KEY=$KEY" >> "$ENV_FILE"
fi
echo "ADMIN_API_KEY set in $ENV_FILE"
echo "Value: $KEY"
