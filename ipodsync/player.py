"""Écoute d'un aperçu : afplay sur macOS, winsound sur Windows."""
import subprocess

from .media import tool
from .plateforme import NO_WINDOW, WINDOWS


class _WindowsPlayer:
    """winsound ne lit que le WAV : l'aperçu est d'abord converti."""

    def __init__(self, path):
        import winsound
        self._sound, wav = winsound, path.with_suffix(".wav")
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(path), "-vn", str(wav)],
                       check=True, capture_output=True, **NO_WINDOW)
        winsound.PlaySound(str(wav), winsound.SND_FILENAME | winsound.SND_ASYNC)
        self._playing = True

    def poll(self):
        return None if self._playing else 0

    def terminate(self):
        self._sound.PlaySound(None, 0)
        self._playing = False


def play(path):
    """Lance la lecture ; l'objet rendu a poll() et terminate()."""
    if WINDOWS:
        return _WindowsPlayer(path)
    return subprocess.Popen(["/usr/bin/afplay", str(path)])
