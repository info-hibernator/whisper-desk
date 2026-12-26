#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"

if [[ ! -x "$HOME/whisper-venv/bin/whisper" ]] && ! command -v whisper >/dev/null 2>&1; then
  echo "Whisper CLI not found. Expected $HOME/whisper-venv/bin/whisper." >&2
  echo "Activate/install your Whisper environment, or set WHISPER_EXECUTABLE." >&2
  exit 1
fi

exec python3 native_app.py
