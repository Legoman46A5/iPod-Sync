"""Lecture des métadonnées audio (ffprobe)."""
import dataclasses
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from .i18n import tr
from .plateforme import NO_WINDOW

# codec -> (extension sur l'iPod, code audio_format). Le code ALAC reste à valider sur l'iPod.
FORMATS = {"mp3": (".mp3", 301), "aac": (".m4a", 502), "alac": (".m4a", 502)}
LOSSLESS = ("flac", "alac", "ape", "wavpack", "tta")


def find_tool(name):
    """Outil embarqué dans l'application, sinon celui de la machine (ou None)."""
    bundled = getattr(sys, "_MEIPASS", None)
    return ((bundled and shutil.which(name, path=bundled)) or shutil.which(name)
            or shutil.which(name, path="/opt/homebrew/bin:/usr/local/bin"))


def tool(name):
    """Chemin de ffmpeg/ffprobe, y compris depuis une application lancée par le Finder."""
    found = find_tool(name)
    if not found:
        raise MediaError(tr("{name} introuvable (brew install ffmpeg)").format(name=name))
    return found


class MediaError(Exception):
    pass


@dataclasses.dataclass
class Track:
    path: pathlib.Path
    title: str
    artist: str
    album: str
    album_artist: str
    composer: str
    genre: str
    year: int
    track_number: int
    track_count: int
    disc_number: int
    disc_count: int
    compilation: int
    duration_ms: int
    size: int
    extension: str
    audio_format: int
    has_cover: bool = False
    released: str = ""  # date de sortie complète, AAAA-MM-JJ


def full_date(text):
    """AAAA-MM-JJ si le texte donne une date entière (et pas seulement l'année), sinon ""."""
    match = re.match(r"(\d{4})-?(\d\d)-?(\d\d)", str(text or ""))
    try:
        return datetime.date(*map(int, match.groups())).isoformat() if match else ""
    except ValueError:
        return ""


def _pair(text):
    parts = (str(text or "") + "/").split("/")
    num = lambda s: int(s) if s.strip().isdigit() else 0
    return num(parts[0]), num(parts[1])


def _inspect(path):
    run = subprocess.run(
        [tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json",
         str(path.resolve())], capture_output=True, **NO_WINDOW)
    if run.returncode:
        raise MediaError(tr("{name} : fichier illisible").format(name=path.name))
    data = json.loads(run.stdout)
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not audio:
        raise MediaError(tr("{name} : aucune piste audio").format(name=path.name))
    return data, audio


def _native(data, audio):
    codec, container = audio.get("codec_name"), data["format"].get("format_name", "")
    if int(audio.get("sample_rate", 0)) > 48000 or int(audio.get("channels", 2)) > 2:
        return False
    if codec == "mp3":
        return container == "mp3"
    if codec == "alac" and int(audio.get("bits_per_raw_sample") or 16) > 16:
        return False
    return codec in FORMATS and "mp4" in container


def prepare(path, workdir):
    """Renvoie un Track lisible par l'iPod, en convertissant dans `workdir` si nécessaire."""
    path = pathlib.Path(path)
    data, audio = _inspect(path)
    if _native(data, audio):
        return probe(path)
    codec = audio.get("codec_name", "")
    lossless = codec in LOSSLESS or codec.startswith("pcm_")
    rate = min(int(audio.get("sample_rate", 44100)), 48000)
    if codec == "aac" and int(audio.get("sample_rate", 0)) <= 48000 and audio.get("channels", 2) <= 2:
        encode = ["-c:a", "copy"]
    elif lossless:
        encode = ["-c:a", "alac", "-sample_fmt", "s16p", "-ar", str(rate), "-ac", "2"]
    else:
        encode = ["-c:a", "aac", "-b:a", "256k", "-ar", str(rate), "-ac", "2"]
    out = pathlib.Path(tempfile.mkdtemp(dir=workdir)) / f"{path.stem}.m4a"
    run = subprocess.run(
        [tool("ffmpeg"), "-v", "error", "-i", str(path.resolve()), "-map", "0:a:0",
         "-map", "0:v:0?", "-c:v", "copy", "-disposition:v", "attached_pic",
         "-map_metadata", "0", *encode, str(out)], capture_output=True, **NO_WINDOW)
    if run.returncode:
        raise MediaError(tr("{name} : conversion impossible").format(name=path.name))
    track = probe(out)
    if track.title == out.stem:
        track.title = path.stem
    return track


def probe(path):
    path = pathlib.Path(path)
    data, audio = _inspect(path)
    if not _native(data, audio):
        raise MediaError(tr("{name} : format non lisible tel quel par l'iPod").format(name=path.name))
    codec = audio["codec_name"]
    tags = {k.lower(): v for k, v in (audio.get("tags") or {}).items()}
    tags.update({k.lower(): v for k, v in (data["format"].get("tags") or {}).items()})
    get = lambda k: str(tags.get(k, "")).strip()
    year = get("date")[:4]
    track, tracks = _pair(get("track"))
    disc, discs = _pair(get("disc"))
    ext, fmt = FORMATS[codec]
    return Track(
        path=path, title=get("title") or path.stem, artist=get("artist"), album=get("album"),
        album_artist=get("album_artist"), composer=get("composer"), genre=get("genre"),
        year=int(year) if year.isdigit() else 0, track_number=track, track_count=tracks,
        disc_number=disc, disc_count=discs, compilation=int(get("compilation") == "1"),
        duration_ms=round(float(data["format"]["duration"]) * 1000),
        size=path.stat().st_size, extension=ext, audio_format=fmt,
        has_cover=any(s.get("codec_type") == "video" for s in data["streams"]), released=full_date(get("date")))
