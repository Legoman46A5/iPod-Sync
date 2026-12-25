#!/bin/sh
# Construit dist/iPod Sync.app (Apple Silicon). Nécessite libimobiledevice et ffmpeg via Homebrew.
set -e
cd "$(dirname "$0")/.."
.venv/bin/pyinstaller --noconfirm --windowed --name "iPod Sync" \
    --osx-bundle-identifier local.ipodsync --icon assets/icone.icns --paths . \
    --collect-all ytmusicapi --collect-all yt_dlp --collect-all yt_dlp_ejs --collect-all certifi \
    scripts/lanceur.py
rm -rf build "iPod Sync.spec"  # fichiers intermédiaires, non lançables
echo "Application : dist/iPod Sync.app"
