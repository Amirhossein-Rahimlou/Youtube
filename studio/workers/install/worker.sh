#!/bin/sh
# Studio worker installer for Linux. Served by the controller at /install/worker.sh.
#   curl -fsSL http://<controller>:8765/install/worker.sh | sh -s -- --server http://<controller>:8765 --join <token> [--name NAME]
#   ... | sh -s -- --uninstall
# Installs per user into ~/.studio-worker: own Python venv, the one-file agent, a systemd user service
# (or a @reboot cron line without systemd). The controller sends code and task files by itself.
# Tools for render tasks (ffmpeg, node, git) come from the system package manager; this script names the missing ones.
set -eu
SERVER=""; JOIN=""; NAME="$(hostname)"; UNINSTALL=0
while [ $# -gt 0 ]; do
  case "$1" in
    --server) SERVER="${2%/}"; shift 2;;
    --join) JOIN="$2"; shift 2;;
    --name) NAME="$2"; shift 2;;
    --uninstall) UNINSTALL=1; shift;;
    *) echo "unknown option $1"; exit 2;;
  esac
done
DIR="${STUDIO_WORKER_HOME:-$HOME/.studio-worker}"
say() { printf '[studio] %s\n' "$*"; }

stop_agent() {
  if command -v systemctl >/dev/null 2>&1 && systemctl --user list-unit-files studio-worker.service >/dev/null 2>&1; then
    systemctl --user disable --now studio-worker.service >/dev/null 2>&1 || true
    rm -f "$HOME/.config/systemd/user/studio-worker.service"; systemctl --user daemon-reload || true
  fi
  (crontab -l 2>/dev/null | grep -v studio_worker.py) | crontab - 2>/dev/null || true
  pkill -f "$DIR/studio_worker.py" 2>/dev/null || true
}

if [ "$UNINSTALL" = 1 ]; then stop_agent; rm -rf "$DIR"; say "Removed. Also revoke this worker in the dashboard."; exit 0; fi
[ -n "$SERVER" ] && [ -n "$JOIN" ] || { echo "use --server http://<controller>:8765 --join <token>"; exit 2; }

say "1/4 Python"
PY="$(command -v python3 || true)"
[ -n "$PY" ] && "$PY" -c 'import sys; sys.exit(sys.version_info < (3,10))' || { echo "Python 3.10+ needed (e.g. sudo apt install python3 python3-venv)"; exit 1; }
for t in ffmpeg node git bash; do command -v "$t" >/dev/null 2>&1 || say "missing tool: $t (render tasks need it; e.g. sudo apt install $t)"; done

say "2/4 agent in $DIR"
stop_agent
mkdir -p "$DIR"
[ -x "$DIR/venv/bin/python" ] || "$PY" -m venv "$DIR/venv" || { echo "venv failed (sudo apt install python3-venv)"; exit 1; }
"$DIR/venv/bin/python" -m pip install -q --disable-pip-version-check --upgrade pip psutil >/dev/null
curl -fsSL "$SERVER/install/agent.py" -o "$DIR/studio_worker.py"
[ -f "$DIR/worker.env" ] || cat > "$DIR/worker.env" <<'EOF'
# API keys this PC may use (KEY=VALUE). Restart the agent after a change: systemctl --user restart studio-worker
# GEMINI_API_KEY=
# PIXABAY_API_KEY=
# PEXELS_API_KEY=
# YOUTUBE_CLIENT_ID=
# YOUTUBE_CLIENT_SECRET=
# YOUTUBE_REFRESH_TOKEN=
# STUDIO_MAX_TASKS=1
EOF
chmod 600 "$DIR/worker.env"

say "3/4 joining $SERVER as $NAME"
"$DIR/venv/bin/python" "$DIR/studio_worker.py" --home "$DIR" enroll --server "$SERVER" --join "$JOIN" --name "$NAME"

say "4/4 start automatically"
CMD="$DIR/venv/bin/python $DIR/studio_worker.py --home $DIR run --log $DIR/worker.log"
if command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
  mkdir -p "$HOME/.config/systemd/user"
  cat > "$HOME/.config/systemd/user/studio-worker.service" <<EOF
[Unit]
Description=Studio worker agent
After=network-online.target

[Service]
ExecStart=$CMD
Restart=always
RestartSec=30

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now studio-worker.service
  say "systemd user service studio-worker started (to run without a login: sudo loginctl enable-linger $USER)"
else
  (crontab -l 2>/dev/null | grep -v studio_worker.py; echo "@reboot $CMD") | crontab -
  nohup $CMD >/dev/null 2>&1 &
  say "started; a @reboot cron line starts it after a restart"
fi
say "Done. Log: $DIR/worker.log  API keys: $DIR/worker.env"
