#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"

build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT

mkdir -p "$build_dir/whisper-workbench"
install -m 0644 native_app.py README.txt "$build_dir/whisper-workbench/"
install -m 0755 run.sh uninstall.sh "$build_dir/whisper-workbench/"
tar -czf "$build_dir/payload.tar.gz" -C "$build_dir" whisper-workbench

deb_root="$build_dir/deb-root"
mkdir -p \
  "$deb_root/DEBIAN" \
  "$deb_root/opt/whisper-desk" \
  "$deb_root/usr/bin" \
  "$deb_root/usr/share/whisper-desk" \
  "$deb_root/usr/share/applications"
cat > "$deb_root/DEBIAN/control" <<'CONTROL'
Package: whisper-desk
Version: 1.3.1
Section: sound
Priority: optional
Architecture: all
Depends: python3, python3-tk, tkdnd, ffmpeg
Maintainer: Whisper Desk contributors
Description: Native local audio transcription GUI for OpenAI Whisper
 A native desktop application for transcribing audio with a local Whisper CLI.
 Audio is processed on the user's own computer without opening a browser.
CONTROL
install -m 0644 native_app.py README.txt "$deb_root/opt/whisper-desk/"
install -m 0755 uninstall.sh "$deb_root/usr/share/whisper-desk/uninstall.sh"
cat > "$deb_root/usr/bin/whisper-desk" <<'LAUNCHER'
#!/bin/sh
set -eu
exec /usr/bin/python3 /opt/whisper-desk/native_app.py "$@"
LAUNCHER
chmod 0755 "$deb_root/usr/bin/whisper-desk"
cat > "$deb_root/usr/bin/uninstall-whisper-desk" <<'UNINSTALLER'
#!/bin/sh
set -eu
exec /bin/sh /usr/share/whisper-desk/uninstall.sh
UNINSTALLER
chmod 0755 "$deb_root/usr/bin/uninstall-whisper-desk"
cat > "$deb_root/usr/share/applications/whisper-desk.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Whisper Desk
Comment=Local audio transcription with Whisper
Exec=whisper-desk
Terminal=false
Categories=AudioVideo;Audio;
DESKTOP
chmod 0644 "$deb_root/usr/share/applications/whisper-desk.desktop"
dpkg-deb --build --root-owner-group "$deb_root" whisper-desk.deb >/dev/null

cat > whisper-desk-linux.run <<'INSTALLER'
#!/bin/sh
set -eu

APP_NAME="Whisper Desk"
INSTALL_DIR="$HOME/.local/share/whisper-desk"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"

for command_name in python3 tar base64; do
  if ! command -v "$command_name" >/dev/null 2>&1; then
    printf '%s is required to install %s.\n' "$command_name" "$APP_NAME" >&2
    exit 1
  fi
done

if [ "${HOME:-}" = "" ] || [ ! -d "$HOME" ]; then
  echo "HOME must point to an existing user directory." >&2
  exit 1
fi

temporary_dir=$(mktemp -d "${TMPDIR:-/tmp}/whisper-desk-install.XXXXXX")
trap 'rm -rf -- "$temporary_dir"' EXIT HUP INT TERM

sed '1,/^__WHISPER_DESK_PAYLOAD_BELOW__$/d' "$0" |
  base64 --decode |
  tar -xzf - -C "$temporary_dir"

source_dir="$temporary_dir/whisper-workbench"
mkdir -p "$INSTALL_DIR" "$BIN_DIR" "$DESKTOP_DIR"
install -m 0644 "$source_dir/native_app.py" "$INSTALL_DIR/native_app.py"
install -m 0644 "$source_dir/README.txt" "$INSTALL_DIR/README.txt"
install -m 0755 "$source_dir/run.sh" "$INSTALL_DIR/run.sh"
install -m 0755 "$source_dir/uninstall.sh" "$INSTALL_DIR/uninstall.sh"

cat > "$BIN_DIR/whisper-desk" <<'LAUNCHER'
#!/bin/sh
set -eu
APP_DIR="$HOME/.local/share/whisper-desk"
cd "$APP_DIR"
exec python3 native_app.py "$@"
LAUNCHER
chmod 0755 "$BIN_DIR/whisper-desk"
cat > "$BIN_DIR/uninstall-whisper-desk" <<'UNINSTALLER'
#!/bin/sh
set -eu
exec /bin/sh "$HOME/.local/share/whisper-desk/uninstall.sh"
UNINSTALLER
chmod 0755 "$BIN_DIR/uninstall-whisper-desk"

python3 - "$BIN_DIR/whisper-desk" "$DESKTOP_DIR/whisper-desk.desktop" <<'PY'
import sys

launcher, desktop_file = sys.argv[1:]
escaped = launcher.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
with open(desktop_file, "w", encoding="utf-8") as target:
    target.write(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Whisper Desk\n"
        "Comment=Local audio transcription with Whisper\n"
        f'Exec="{escaped}"\n'
        "Terminal=false\n"
        "Categories=AudioVideo;Audio;\n"
    )
PY
chmod 0644 "$DESKTOP_DIR/whisper-desk.desktop"

printf '%s installed for user %s.\n' "$APP_NAME" "$(id -un 2>/dev/null || echo user)"
printf 'Launch it from the applications menu or run: %s/whisper-desk\n' "$BIN_DIR"
if [ ! -x "$HOME/whisper-venv/bin/whisper" ] && ! command -v whisper >/dev/null 2>&1; then
  echo "Note: Whisper CLI was not detected. Install it or set WHISPER_EXECUTABLE before launching."
fi
echo "No sudo was used. This native desktop app does not open a network listener."
exit 0
__WHISPER_DESK_PAYLOAD_BELOW__
INSTALLER

base64 --wrap=76 "$build_dir/payload.tar.gz" >> whisper-desk-linux.run
chmod 0755 whisper-desk-linux.run

rm -f whisper-desk-local.zip
zip -q whisper-desk-local.zip README.txt whisper-desk-linux.run whisper-desk.deb

sha256sum whisper-desk.deb whisper-desk-linux.run whisper-desk-local.zip
