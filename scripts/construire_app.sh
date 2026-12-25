#!/bin/sh
# Construit dist/iPod Sync.app (Apple Silicon), autonome. La construction nécessite Homebrew
# (libimobiledevice, quickjs-ng) ; l'application obtenue n'en a plus besoin.
set -e
cd "$(dirname "$0")/.."
# Outils embarqués : PyInstaller ajoute aussi les bibliothèques dont ils dépendent.
BREW="$(brew --prefix)"
# ffmpeg réduit à l'audio et aux pochettes : bien plus petit que celui de Homebrew.
[ -x vendor/ffmpeg ] || sh scripts/construire_ffmpeg.sh
.venv/bin/pyinstaller --noconfirm --windowed --name "iPod Sync" \
    --osx-bundle-identifier local.ipodsync --icon assets/icone.icns --paths . \
    --add-binary "vendor/ffmpeg:." --add-binary "vendor/ffprobe:." \
    --add-binary "$BREW/opt/quickjs-ng/bin/qjs:." \
    --add-binary "$BREW/lib/libimobiledevice-1.0.dylib:." \
    --add-binary "$BREW/lib/libplist-2.0.dylib:." \
    --collect-all ytmusicapi --collect-all yt_dlp --collect-all yt_dlp_ejs --collect-all certifi \
    scripts/lanceur.py
rm -rf build "iPod Sync.spec"  # fichiers intermédiaires, non lançables
echo "Application : dist/iPod Sync.app"
