#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python prepare_tts.py
.venv/bin/python app.py --prepare vi zh es fr
if [[ "${1:-}" == "--voice" ]]; then
 .venv/bin/python -m pip install --only-binary=:all: -r requirements-voice.txt
 .venv/bin/python app.py --voice
fi
echo "Run ./start.sh to launch."
