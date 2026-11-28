#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

ORIGIN="$1"
SERVER_NAME="$2"
APP=/opt/yunxu-agent-workbench

mkdir -p "$APP"
tar -xzf /tmp/yunxu-src.tar.gz -C "$APP"

apt-get update
apt-get install -y ca-certificates curl nginx ufw

if ! command -v docker >/dev/null 2>&1; then
  apt-get install -y docker.io
fi
systemctl enable --now docker

COMPOSE=""
if docker compose version >/dev/null 2>&1; then
  COMPOSE="docker compose"
else
  apt-get install -y docker-compose-v2 >/dev/null 2>&1 || true
  if docker compose version >/dev/null 2>&1; then
    COMPOSE="docker compose"
  elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE="docker-compose"
  else
    echo "ERROR: docker compose 不可用" >&2
    exit 1
  fi
fi

cat > "$APP/.env" <<EOF
WORKBENCH_ORIGIN=$ORIGIN
WORKBENCH_SECURE_COOKIES=0
EOF

cd "$APP"
$COMPOSE -f compose.yaml -f compose.prod.yaml up -d --build

install -m 0644 /tmp/nginx-yunxu.conf /etc/nginx/sites-available/yunxu
ln -sf /etc/nginx/sites-available/yunxu /etc/nginx/sites-enabled/yunxu
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable --now nginx
systemctl reload nginx

SSH_PORT=$(sshd -T 2>/dev/null | awk '/^port /{print $2; exit}' || true)
SSH_PORT=${SSH_PORT:-22}
ufw allow "$SSH_PORT"/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    echo "HEALTH_OK"
    curl -fsS http://127.0.0.1:8000/api/health
    echo
    exit 0
  fi
  sleep 2
done
echo "ERROR: service did not become healthy" >&2
$COMPOSE -f compose.yaml -f compose.prod.yaml logs --tail=80 >&2 || true
exit 1
