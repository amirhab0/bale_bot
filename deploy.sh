#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="${BALE_INSTALL_DIR:-/opt/balebot}"
SERVICE_NAME="bale-birthday-bot"
SERVICE_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
RUN_USER="${SUDO_USER:-$(id -un)}"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run this script with sudo: sudo ./deploy.sh" >&2
  exit 1
fi

if ! id "${RUN_USER}" >/dev/null 2>&1; then
  echo "User ${RUN_USER} does not exist." >&2
  exit 1
fi

command -v python3 >/dev/null || {
  echo "python3 is required." >&2
  exit 1
}

mkdir -p "${PROJECT_DIR}"
cp "${SOURCE_DIR}"/*.py "${SOURCE_DIR}"/requirements.txt "${SOURCE_DIR}"/.env.example "${PROJECT_DIR}/"

if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
  if [[ -f "${SOURCE_DIR}/.env" ]]; then
    cp "${SOURCE_DIR}/.env" "${PROJECT_DIR}/.env"
  else
    cp "${PROJECT_DIR}/.env.example" "${PROJECT_DIR}/.env"
    chown "${RUN_USER}:${RUN_USER}" "${PROJECT_DIR}/.env"
    chmod 600 "${PROJECT_DIR}/.env"
    echo "Created ${PROJECT_DIR}/.env. Set BALE_BOT_TOKEN and OWNER_ID, then run deploy.sh again."
    exit 0
  fi
  chown "${RUN_USER}:${RUN_USER}" "${PROJECT_DIR}/.env"
  chmod 600 "${PROJECT_DIR}/.env"
fi

if grep -Eq '^(BALE_BOT_TOKEN|BOT_TOKEN)=(your_bale_bot_token_here|123456789:)' "${PROJECT_DIR}/.env"; then
  echo "Set a real BALE_BOT_TOKEN in ${PROJECT_DIR}/.env before deploying." >&2
  exit 1
fi

if ! grep -Eq '^OWNER_ID=[1-9][0-9]*$' "${PROJECT_DIR}/.env"; then
  echo "Set a numeric OWNER_ID in ${PROJECT_DIR}/.env before deploying." >&2
  exit 1
fi

python3 -m venv "${PROJECT_DIR}/.venv"
"${PROJECT_DIR}/.venv/bin/python" -m pip install --upgrade pip
"${PROJECT_DIR}/.venv/bin/pip" install -r "${PROJECT_DIR}/requirements.txt"

chown -R "${RUN_USER}:${RUN_USER}" "${PROJECT_DIR}"
chmod 600 "${PROJECT_DIR}/.env"

cat > "${SERVICE_PATH}" <<EOF
[Unit]
Description=Bale birthday reminder bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${PROJECT_DIR}
EnvironmentFile=${PROJECT_DIR}/.env
ExecStart=${PROJECT_DIR}/.venv/bin/python ${PROJECT_DIR}/bale_main.py
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
ReadWritePaths=${PROJECT_DIR}

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}.service"
systemctl restart "${SERVICE_NAME}.service"
systemctl --no-pager --full status "${SERVICE_NAME}.service" || true

echo "Installed and started ${SERVICE_NAME}.service"
