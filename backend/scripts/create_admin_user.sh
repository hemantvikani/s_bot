#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR=$(dirname "$(realpath "$0")")
REPO_ROOT=$(realpath "$SCRIPT_DIR/../..")
ENV_FILE="$REPO_ROOT/.env"
if [ ! -f "$ENV_FILE" ]; then
  echo ".env not found in repo root" >&2
  exit 1
fi
ADMIN_KEY=$(grep '^ADMIN_API_KEY=' "$ENV_FILE" | sed 's/^ADMIN_API_KEY=//')
if [ -z "$ADMIN_KEY" ]; then
  read -rp "ADMIN_API_KEY not set in .env. Enter key: " ADMIN_KEY
fi
if [ $# -lt 5 ]; then
  echo "Usage: create_admin_user.sh <username> <email> <full_name> <date_of_birth> <password>"
  exit 1
fi
USERNAME=$1
EMAIL=$2
FULLNAME=$3
DOB=$4
PASSWORD=$5

curl -s -X POST http://localhost:8001/api/admin/users \
  -H "Content-Type: application/json" \
  -H "X-Admin-Key: $ADMIN_KEY" \
  -d "$(jq -n --arg u "$USERNAME" --arg e "$EMAIL" --arg f "$FULLNAME" --arg d "$DOB" --arg p "$PASSWORD" '{username:$u,email:$e,full_name:$f,date_of_birth:$d,password:$p}')"
