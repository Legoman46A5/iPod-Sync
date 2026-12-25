#!/bin/sh
# Fabrique dist/iPod Sync.dmg à partir de l'application construite (construire_app.sh).
set -e
cd "$(dirname "$0")/.."
[ -d "dist/iPod Sync.app" ] || sh scripts/construire_app.sh
CONTENU="$(mktemp -d)"
trap 'rm -rf "$CONTENU"' EXIT
ditto "dist/iPod Sync.app" "$CONTENU/iPod Sync.app"
ln -s /Applications "$CONTENU/Applications"
hdiutil create -quiet -ov -volname "iPod Sync" -srcfolder "$CONTENU" -format ULMO "dist/iPod Sync.dmg"
echo "Installateur : dist/iPod Sync.dmg"
