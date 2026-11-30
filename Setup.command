#!/bin/bash
# Live Album: one-time setup on your Mac. Double-click this file.
# It installs the free tools Live Album uses, then builds the app into Applications.
# Nothing is uploaded and nothing is paid for. Run it again any time to update.
set -e
cd "$(dirname "$0")"
REPO="$(pwd)"
SUPPORT="$HOME/Library/Application Support/Live Album"
APP="$HOME/Applications/Live Album.app"

say() { printf "\n\033[1m%s\033[0m\n" "$1"; }
step=0; total=6
next() { step=$((step + 1)); say "[$step of $total] $1"; }

if [ "$(uname -m)" != "arm64" ]; then
  echo "This is set up for Apple silicon Macs. It may still work, but will be slower."
fi

next "Checking Apple's developer tools"
if ! xcode-select -p >/dev/null 2>&1; then
  echo "A window will ask to install Apple's Command Line Tools. Click Install, wait for it to finish,"
  echo "then double-click Setup again."
  xcode-select --install || true
  exit 0
fi

next "Checking Homebrew (the free installer for ffmpeg and Python)"
if ! command -v brew >/dev/null 2>&1; then
  [ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
fi
if ! command -v brew >/dev/null 2>&1; then
  read -r -p "Homebrew is not installed. Install it now? It will ask for your Mac password. (y/n) " yes
  if [ "$yes" != "y" ]; then echo "Setup stopped. Nothing was changed."; exit 1; fi
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  eval "$(/opt/homebrew/bin/brew shellenv)"
fi

next "Installing ffmpeg, Python and deno (yt-dlp needs deno for YouTube)"
brew install ffmpeg python@3.12 deno

next "Setting up the engine (free, runs on this Mac)"
mkdir -p "$SUPPORT"
PY="$(brew --prefix python@3.12)/bin/python3.12"
[ -x "$SUPPORT/venv/bin/python3" ] || "$PY" -m venv "$SUPPORT/venv"
"$SUPPORT/venv/bin/python3" -m pip install --upgrade pip >/dev/null
"$SUPPORT/venv/bin/python3" -m pip install --upgrade -r "$REPO/engine/requirements.txt"

next "Fetching the free speech model (about 145 MB, once; it then works offline)"
"$SUPPORT/venv/bin/python3" -c "
import sys; sys.path.insert(0, '$REPO/engine')
from livealbum import words
if not words.available():
    print('The speech model package is missing: shows will be cut without listening to the words')
elif words.downloaded():
    print('Speech model already here')
else:
    from faster_whisper import download_model
    download_model(words.MODEL, cache_dir=str(words.models_dir()))
    print('Speech model ready')
" || echo "The speech model didn't download. Live Album still works; run this again to try once more."

next "Building the Live Album app and its icon"
BUILD="$(mktemp -d)"
mkdir -p "$BUILD/Live Album.app/Contents/MacOS" "$BUILD/Live Album.app/Contents/Resources"
swiftc -O -swift-version 5 -parse-as-library "$REPO/mac/LiveAlbum.swift" "$REPO"/mac/window/*.swift -framework AppKit -framework WebKit \
  -o "$BUILD/Live Album.app/Contents/MacOS/LiveAlbum"
cp "$REPO/mac/Info.plist" "$BUILD/Live Album.app/Contents/Info.plist"
"$SUPPORT/venv/bin/python3" "$REPO/mac/make_icon.py" "$BUILD" >/dev/null
iconutil -c icns "$BUILD/LiveAlbum.iconset" -o "$BUILD/Live Album.app/Contents/Resources/LiveAlbum.icns"
rsync -a --delete --exclude __pycache__ "$REPO/engine/" "$BUILD/Live Album.app/Contents/Resources/engine/"
rsync -a --delete "$REPO/ui/" "$BUILD/Live Album.app/Contents/Resources/ui/"
codesign --force --deep --sign - "$BUILD/Live Album.app"
mkdir -p "$HOME/Applications"
rm -rf "$APP"
mv "$BUILD/Live Album.app" "$APP"
rm -rf "$BUILD"

say "Checking everything works"
"$SUPPORT/venv/bin/python3" -c "
import sys; sys.path.insert(0, '$REPO/engine')
from livealbum import listen
print('Engine OK' if listen.load_model() else 'Engine OK, but the listening model did not load: cuts will use the simple ear')"
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libmp3lame && echo "ffmpeg OK (MP3 and FLAC)"
"$SUPPORT/venv/bin/python3" -c "
import sys; sys.path.insert(0, '$REPO/engine')
from livealbum import extract
print('Resampling: soxr' if extract.has_soxr() else 'Resampling: ffmpeg\'s own, set to its best (this ffmpeg has no soxr, which is fine)')"
"$SUPPORT/venv/bin/python3" -m yt_dlp --version >/dev/null && echo "yt-dlp OK"
[ -d "$HOME/Library/Application Support/shakusky-brain" ] && echo "shakusky's brain found: Live Album will send it notes" \
  || echo "shakusky's brain not found on this Mac: Live Album works the same, it just sends no notes"

say "Done. Live Album is in your Applications folder. Opening it now."
echo "Drag it to your Dock to keep it there. Run Setup again now and then to update yt-dlp."
open "$APP"
