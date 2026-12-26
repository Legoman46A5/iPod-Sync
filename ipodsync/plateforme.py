"""Ce qui diffère entre macOS et Windows."""
import os
import pathlib
import re
import subprocess
import sys

WINDOWS = sys.platform == "win32"
# Sans ce drapeau, chaque appel à ffmpeg ouvre une console par-dessus l'application.
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


def masquer_consoles():
    """Aucune console pour les programmes lancés, y compris par yt-dlp.

    Pour l'application construite, qui n'a pas de console à leur prêter.
    """
    if not WINDOWS:
        return
    start = subprocess.Popen.__init__

    def quiet(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        start(self, *args, **kwargs)

    subprocess.Popen.__init__ = quiet


def data_dir():
    """Dossier des données de l'application construite."""
    if WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData/Local"
    else:
        base = pathlib.Path.home() / "Library/Application Support"
    return pathlib.Path(base) / "iPodSync"


def safe_name(name):
    """Retire les caractères interdits dans un nom de fichier."""
    if WINDOWS:
        return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).rstrip(". ")
    return re.sub(r"[/:\x00]", "_", name)
