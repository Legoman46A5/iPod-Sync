#!/bin/sh
# Dépendances (à lancer une fois, avec connexion Internet).
set -e
cd "$(dirname "$0")/.."
brew install libimobiledevice ffmpeg uv quickjs-ng
uv venv --allow-existing --python 3.12 .venv
uv pip install --python .venv/bin/python 'PySide6-Essentials>=6.7' 'pyinstaller>=6.10' ytmusicapi 'yt-dlp[default]'
