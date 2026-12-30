#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
if [ -f requirements.txt ]; then
  .venv/bin/pip install -r requirements.txt
fi
.venv/bin/pip install --upgrade pyinstaller

.venv/bin/pyinstaller --noconfirm --clean MotionBox.spec

echo "Done -> dist/"
echo "User data (projects, scripts, library.json) lives in ~/MotionBox when running the packaged app."

