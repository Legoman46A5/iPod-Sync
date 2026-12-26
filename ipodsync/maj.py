"""Mises à jour : demande à GitHub le numéro de la dernière version publiée.

Rien n'est téléchargé ni installé : l'application propose seulement d'ouvrir la page.
"""
import json
import re
import ssl
import urllib.request

from . import __version__
from .plateforme import WINDOWS

PAGE = "https://github.com/Legoman46A5/iPod-Sync/releases/latest"
API = "https://api.github.com/repos/Legoman46A5/iPod-Sync/releases/latest"


def _numbers(version):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", version)
    return tuple(map(int, match.groups())) if match else None


def newer(tag, current=__version__):
    found = _numbers(tag)
    return found is not None and found > _numbers(current)


def check():
    """Le numéro de la version plus récente, ou None (à jour, hors ligne, réponse illisible)."""
    try:
        context = ssl.create_default_context()
        if not WINDOWS:  # l'application construite pour Mac n'a pas d'autres certificats
            import certifi

            context.load_verify_locations(certifi.where())
        request = urllib.request.Request(API, headers={"User-Agent": "iPodSync"})
        with urllib.request.urlopen(request, timeout=10, context=context) as answer:
            tag = json.load(answer)["tag_name"]
        return tag.lstrip("v") if newer(tag) else None
    except (OSError, ValueError, KeyError, TypeError, ImportError):
        return None
