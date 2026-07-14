#!/usr/bin/env bash
# VPS connection script — factible@31.220.50.171
# Requires: factible_newdevice.enc + VPS_PASS env var (or prompt)
set -euo pipefail

ENC_FILE="${1:-factible_newdevice.enc}"
KEY_FILE="$HOME/.ssh/factible_ed25519"
VPS_USER="factible"
VPS_HOST="31.220.50.171"

if [[ ! -f "$ENC_FILE" ]]; then
  echo "Error: archivo encriptado no encontrado: $ENC_FILE" >&2
  exit 1
fi

PASS="${VPS_PASS:-}"
if [[ -z "$PASS" ]]; then
  read -rsp "Contraseña de desencripción: " PASS
  echo
fi

mkdir -p ~/.ssh && chmod 700 ~/.ssh

openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 \
  -in "$ENC_FILE" \
  -out "$KEY_FILE" \
  -pass "pass:$PASS"

chmod 600 "$KEY_FILE"
echo "Llave lista. Conectando a $VPS_USER@$VPS_HOST ..."

exec ssh -i "$KEY_FILE" \
  -o StrictHostKeyChecking=no \
  "$VPS_USER@$VPS_HOST"
