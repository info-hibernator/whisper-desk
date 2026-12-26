#!/bin/sh
set -eu

if command -v dpkg-query >/dev/null 2>&1 &&
   [ "$(dpkg-query -W -f='${db:Status-Status}' whisper-desk 2>/dev/null || true)" = "installed" ]; then
  echo "This is a system package. Removing it with apt (your workspace and Whisper stay installed)."
  sudo apt remove whisper-desk
fi

if [ ! -d "$HOME/.local/share/whisper-desk" ] &&
   [ ! -e "$HOME/.local/bin/whisper-desk" ] &&
   [ ! -e "$HOME/.local/share/applications/whisper-desk.desktop" ]; then
  echo "Whisper Desk application removed. Saved settings and transcripts were not deleted."
  exit 0
fi

printf '%s' "Remove the user-local Whisper Desk app? Transcripts and settings will be kept. [y/N] "
read -r answer
case "$answer" in
  y|Y|yes|YES) ;;
  *) echo "Cancelled."; exit 0 ;;
esac

rm -f "$HOME/.local/bin/whisper-desk" \
  "$HOME/.local/bin/uninstall-whisper-desk" \
  "$HOME/.local/share/applications/whisper-desk.desktop"
rm -rf -- "$HOME/.local/share/whisper-desk"
echo "Whisper Desk app removed. Saved settings and transcripts were not deleted."
