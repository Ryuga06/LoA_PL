#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KEY_OUT="$HOME/.ssh/factible_ed25519"
CONF="$HOME/.ssh/config"

mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"

read -rsp "Passphrase for factible_newdevice.enc: " PASS; echo
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 \
  -in "$SCRIPT_DIR/factible_newdevice.enc" \
  -out "$KEY_OUT" \
  -pass "pass:$PASS"
chmod 600 "$KEY_OUT"

if ! grep -q "Host factible-vps" "$CONF" 2>/dev/null; then
  cat >> "$CONF" <<EOF

Host factible-vps
    HostName 31.220.50.171
    User factible
    IdentityFile ~/.ssh/factible_ed25519
    IdentitiesOnly yes
EOF
fi

echo "Done. Connect with: ssh factible-vps"
