#!/usr/bin/env bash
# Install the studio controller on your own Linux server (Ubuntu/Debian; systemd). Run inside a clone of the repository:
#   sudo bash studio/deploy/install-controller.sh --domain studio.example.com     (HTTPS through Caddy; recommended)
#   sudo bash studio/deploy/install-controller.sh --ip                            (plain http://<server-ip>:8765)
# Options: --port 8765, --user <account that runs the service> (default: owner of the repository folder).
#
# What it does: Python venv with studio/requirements.txt, the admin token in studio/.env (made once), a systemd
# service "studio" (starts at boot, restarts on failure), firewall (ufw) rules, and with --domain a Caddy reverse
# proxy that gets and renews a free Let's Encrypt certificate. Workers and the dashboard then use
# https://<domain> from anywhere. The domain's DNS A record must point at this server first, and ports 80 and 443
# must be open in the hosting provider's firewall.
set -euo pipefail
DOMAIN=""; PORT=8765; USE_IP=0
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
RUN_USER="$(stat -c %U "$REPO")"
while [ $# -gt 0 ]; do
  case "$1" in
    --domain) DOMAIN="$2"; shift 2;;
    --ip) USE_IP=1; shift;;
    --port) PORT="$2"; shift 2;;
    --user) RUN_USER="$2"; shift 2;;
    *) echo "unknown option $1"; exit 2;;
  esac
done
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
[ -n "$DOMAIN" ] || [ "$USE_IP" = 1 ] || { echo "use --domain <name> (HTTPS) or --ip (plain HTTP)"; exit 2; }
say() { printf '[studio] %s\n' "$*"; }

say "1/5 packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip git curl >/dev/null

say "2/5 Python venv"
sudo -u "$RUN_USER" python3 -m venv "$REPO/studio/.venv"
sudo -u "$RUN_USER" "$REPO/studio/.venv/bin/pip" install -q --disable-pip-version-check -r "$REPO/studio/requirements.txt"

say "3/5 admin token and address"
ENVF="$REPO/studio/.env"
touch "$ENVF"; chown "$RUN_USER" "$ENVF"; chmod 600 "$ENVF"
grep -q '^STUDIO_ADMIN_TOKEN=' "$ENVF" || echo "STUDIO_ADMIN_TOKEN=$(python3 -c 'import secrets;print(secrets.token_urlsafe(24))')" >> "$ENVF"
if [ -n "$DOMAIN" ]; then
  URL="https://$DOMAIN"; HOST=127.0.0.1   # only Caddy reaches the app; the outside sees HTTPS only
else
  IP="$(curl -fsS4 https://api.ipify.org || hostname -I | awk '{print $1}')"
  URL="http://$IP:$PORT"; HOST=0.0.0.0
fi
sed -i '/^STUDIO_PUBLIC_URL=/d' "$ENVF"; echo "STUDIO_PUBLIC_URL=$URL" >> "$ENVF"

say "4/5 service"
cat > /etc/systemd/system/studio.service <<EOF
[Unit]
Description=Studio controller
After=network-online.target
Wants=network-online.target

[Service]
User=$RUN_USER
WorkingDirectory=$REPO
EnvironmentFile=$ENVF
ExecStart=$REPO/studio/.venv/bin/python -m studio serve --host $HOST --port $PORT
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now studio.service
systemctl restart studio.service

say "5/5 network"
if [ -n "$DOMAIN" ]; then
  if ! command -v caddy >/dev/null; then
    apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https gnupg >/dev/null
    curl -fsSL https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -fsSL https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -qq && apt-get install -y -qq caddy >/dev/null
  fi
  cat > /etc/caddy/Caddyfile <<EOF
$DOMAIN {
	encode gzip
	request_body {
		max_size 250MB
	}
	reverse_proxy 127.0.0.1:$PORT {
		transport http {
			read_timeout 30m
			write_timeout 30m
		}
	}
}
EOF
  systemctl reload caddy || systemctl restart caddy
  command -v ufw >/dev/null && ufw status | grep -q active && { ufw allow 80/tcp; ufw allow 443/tcp; } >/dev/null || true
else
  command -v ufw >/dev/null && ufw status | grep -q active && ufw allow "$PORT/tcp" >/dev/null || true
  say "WARNING: plain HTTP. Tokens cross the internet unencrypted. Use --domain for HTTPS when you can."
fi

sleep 3
if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null; then say "controller running"; else say "controller not answering yet: journalctl -u studio -n 50"; fi
say "Done."
say "Dashboard and workers: $URL"
say "Admin token:          grep STUDIO_ADMIN_TOKEN $ENVF"
say "Logs:                 journalctl -u studio -f"
say "Update later:         git pull && sudo systemctl restart studio"
