#!/bin/bash
set -euo pipefail
umask 077
if [[ "$(uname -s)" != Darwin ]]; then echo "Installation macOS uniquement."; exit 1; fi
DIR="$HOME/Library/Application Support/Post-Punk-Daily/Playlists"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$DIR" "$HOME/Library/LaunchAgents"
chmod 700 "$DIR"
cp "$ROOT/scripts/sync_playlists.py" "$ROOT/scripts/soundiiz_mac.py" "$DIR/"
python3 -m venv "$DIR/venv"
"$DIR/venv/bin/python" -m pip install 'playwright>=1.50,<2'
"$DIR/venv/bin/python" -m playwright install chromium
LABEL="com.deghorain.ppd.playlists"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
"$DIR/venv/bin/python" "$DIR/soundiiz_mac.py" --login
"$DIR/venv/bin/python" - "$DIR" "$PLIST" "$LABEL" <<'PY'
import plistlib,sys
from pathlib import Path
d,p,label=sys.argv[1:]
with open(p,"wb") as f:
    plistlib.dump({"Label":label,"ProgramArguments":[d+"/venv/bin/python",d+"/soundiiz_mac.py"],"RunAtLoad":True,
                   "StartInterval":900,"StandardOutPath":d+"/worker.log","StandardErrorPath":d+"/worker.log",
                   "ProcessType":"Background"},f)
PY
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "PPD : vérification toutes les 15 minutes quand la session macOS est ouverte et le Mac éveillé."
echo "Rapport : $DIR/last-report.json"
