"""Catalogue YouTube Music : recherche (ytmusicapi) et téléchargement (yt-dlp).

Utilise Internet, sans aucun compte.
"""
import concurrent.futures
import pathlib
import re
import subprocess
import unicodedata

from .media import MediaError, find_tool, full_date, tool
from .plateforme import NO_WINDOW, WINDOWS, safe_name
from .i18n import LANG, tr

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
# Modes d'accès de yt-dlp, dans l'ordre : « visionos » sert le même AAC sans l'attente de 6 s
# que YouTube impose au mode habituel, gardé en secours.
CLIENTS = (["visionos"], ["default"])

# Les antivirus qui analysent HTTPS signent avec leur propre certificat : seul le magasin
# de Windows le connaît. À faire avant d'importer requests (ytmusicapi) ou yt-dlp.
if WINDOWS:
    try:
        import truststore
    except ImportError:
        pass
    else:
        truststore.inject_into_ssl()


class YouTubeError(MediaError):
    pass


def _catalog():
    try:
        import ytmusicapi
    except ImportError as e:
        raise YouTubeError(tr("YouTube : lancez « sh scripts/installer.sh » puis utilisez "
                              ".venv/bin/python ou l'application")) from e
    return ytmusicapi.YTMusic(language=LANG)


def _artists(entry):
    return ", ".join(a["name"] for a in entry.get("artists") or [] if a.get("name"))


def cover_url(thumbnails, side):
    """Les vignettes Google acceptent une taille demandée dans l'URL."""
    if not thumbnails:
        return None
    url = max(thumbnails, key=lambda t: t.get("width", 0))["url"]
    return re.sub(r"=w\d+-h\d+", f"=w{side}-h{side}", url)


KINDS = {"songs": "song", "albums": "album", "artists": "artist", "playlists": "playlist"}


def _song(r, **extra):
    album = r.get("album")
    album = album if isinstance(album, dict) else {"name": album or ""}
    return {"type": "song", "id": r["videoId"], "titre": r["title"], "artiste": _artists(r),
            "album": album.get("name", ""), "album_id": album.get("id"),
            "duree": r.get("duration") or "", "vignettes": r.get("thumbnails") or [], **extra}


def _collection(kind, ident, title, artist, thumbnails, note=""):
    return {"type": kind, "id": ident, "titre": title, "artiste": artist, "album": note,
            "album_id": None, "duree": "", "vignettes": thumbnails or []}


AUDIO_TRACK = "MUSIC_VIDEO_TYPE_ATV"  # version « morceau » ; les autres types sont des vidéos


def _playable(r):
    return r.get("videoId") and r.get("isAvailable") is not False


def _is_audio(r):
    return _playable(r) and r.get("videoType") == AUDIO_TRACK


def _plain(text):
    """Titre comparable : sans accents, ponctuation ni mentions entre parenthèses."""
    text = re.sub(r"[(\[].*?[)\]]", " ", text or "")
    text = unicodedata.normalize("NFKD", text).casefold()
    return "".join(c for c in text if c.isalnum())


def _audio_version(catalog, track):
    """Le morceau lui-même s'il est audio, sinon son équivalent audio, sinon None."""
    if _is_audio(track):
        return track
    title = track.get("title") or ""
    names = {_plain(a.get("name")) for a in track.get("artists") or []} - {""}
    seconds = track.get("duration_seconds")
    try:
        results = catalog.search(f"{_artists(track)} {title}", filter="songs", limit=5)
    except Exception:
        return None
    for r in results:
        same_artist = not names or names & {_plain(a.get("name")) for a in r.get("artists") or []}
        length = r.get("duration_seconds")
        # Un clip a souvent une intro : on tolère un écart, pas une autre version du titre.
        close = not seconds or not length or abs(seconds - length) <= 45
        if _is_audio(r) and _plain(r.get("title")) == _plain(title) and same_artist and close:
            return r
    return None


def _audio_tracks(catalog, tracks):
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        return [t for t in pool.map(lambda t: _audio_version(catalog, t), tracks) if t]


def search(query, limit=30, kind="songs"):
    """Résultats du catalogue : morceaux, albums, artistes ou playlists."""
    out = []
    for r in _catalog().search(query, filter=kind, limit=limit):
        if kind == "songs" and _is_audio(r):
            out.append(_song(r))
        elif kind == "albums" and r.get("browseId"):
            out.append(_collection("album", r["browseId"], r["title"], _artists(r),
                                   r.get("thumbnails"), str(r.get("year") or "")))
        elif kind == "artists" and r.get("browseId"):
            out.append(_collection("artist", r["browseId"], r.get("artist", ""), "",
                                   r.get("thumbnails")))
        elif kind == "playlists" and r.get("browseId"):
            out.append(_collection("playlist", r["browseId"].removeprefix("VL"), r["title"],
                                   str(r.get("author") or ""), r.get("thumbnails")))
    return out[:limit]


def _album(browse_id):
    catalog = _catalog()
    album = catalog.get_album(browse_id)
    tracks, total = album.get("tracks") or [], album.get("trackCount") or 0
    cover, artist = album.get("thumbnails") or [], _artists(album)
    # La page d'un album désigne souvent les clips ; sa liste « audio » désigne les morceaux.
    audio = {}
    if album.get("audioPlaylistId"):
        try:
            listing = catalog.get_playlist(album["audioPlaylistId"], limit=200).get("tracks") or []
            audio = {_plain(t.get("title")): t for t in listing if _is_audio(t)}
        except Exception:
            pass  # recherche morceau par morceau ci-dessous
    out = []
    for number, original in enumerate(tracks, 1):
        found = audio.get(_plain(original.get("title"))) or _audio_version(
            catalog, {**original, "artists": original.get("artists") or album.get("artists")})
        if not found:
            continue
        t = {**original, "videoId": found["videoId"], "duration": found.get("duration")}
        details = {"date": str(album.get("year") or ""), "album_artist": artist,
                   "track": f"{t.get('trackNumber') or number}/{total or len(tracks)}"}
        song = _song(t, details=details)
        song.update(album=album.get("title", ""), album_id=browse_id, vignettes=cover)
        song["artiste"] = song["artiste"] or artist
        out.append(song)
    return out


def _artist(channel_id):
    """Titres phares, puis tous les albums et singles."""
    catalog = _catalog()
    artist = catalog.get_artist(channel_id)
    name = artist.get("name", "")
    out = [_song(t) for t in (artist.get("songs") or {}).get("results", [])[:5] if _is_audio(t)]
    for section, label in (("albums", "Album"), ("singles", "Single")):
        part = artist.get(section) or {}
        results = part.get("results") or []
        if part.get("params") and part.get("browseId"):
            try:
                results = catalog.get_artist_albums(part["browseId"], part["params"])
            except Exception:
                pass  # l'aperçu de la page artiste reste utilisable
        for r in results:
            if r.get("browseId"):
                note = f"{label} {r.get('year') or ''}".strip()
                out.append(_collection("album", r["browseId"], r["title"], name,
                                       r.get("thumbnails"), note))
    return out


def open_item(item):
    """Contenu d'un album, d'un artiste ou d'une playlist."""
    if item["type"] == "album":
        return _album(item["id"])
    if item["type"] == "artist":
        return _artist(item["id"])
    if item["type"] == "playlist":
        catalog = _catalog()
        tracks = catalog.get_playlist(item["id"], limit=200).get("tracks") or []
        return [_song(t) for t in _audio_tracks(catalog, tracks)]
    return [item]


def songs_of(items):
    """Développe albums et playlists en morceaux (les artistes sont à ouvrir d'abord)."""
    out = []
    for item in items:
        if item["type"] != "artist":
            out += open_item(item)
    return out


def fetch(url):
    from yt_dlp import YoutubeDL
    with YoutubeDL({"quiet": True}) as ydl:
        return ydl.urlopen(url).read()


def _album_details(song):
    """Année et numéro de piste ; facultatifs, donc jamais bloquants."""
    if song.get("details"):
        return song["details"]
    if not song.get("album_id"):
        return {}
    try:
        album = _catalog().get_album(song["album_id"])
    except Exception:
        return {}
    out = {"date": str(album.get("year") or "")}
    for t in album.get("tracks") or []:
        if t.get("title") == song["titre"] and t.get("trackNumber"):
            out["track"] = f"{t['trackNumber']}/{album.get('trackCount') or 0}"
    artists = _artists(album)
    if artists:
        out["album_artist"] = artists
    return out


def tag(audio, cover, metadata, out):
    """Réemballe sans réencoder et inscrit métadonnées et pochette."""
    command = [tool("ffmpeg"), "-v", "error", "-y", "-i", str(audio)]
    if cover:
        command += ["-i", str(cover)]
    command += ["-map", "0:a:0"]
    if cover:
        command += ["-map", "1:v:0", "-c:v", "mjpeg", "-disposition:v", "attached_pic"]
    command += ["-c:a", "copy", "-map_metadata", "-1"]
    for key, value in metadata.items():
        if value:
            command += ["-metadata", f"{key}={value}"]
    if subprocess.run(command + [str(out)], capture_output=True, **NO_WINDOW).returncode:
        raise YouTubeError(tr("préparation impossible : {title}").format(title=metadata.get('title')))


def download(song, workdir, log=print, progress=lambda done, total: None):
    """Télécharge un résultat de search() et renvoie le chemin d'un M4A étiqueté."""
    try:
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError
    except ImportError as e:
        raise YouTubeError(tr("yt-dlp absent : lancez « sh scripts/installer.sh »")) from e
    if not VIDEO_ID.fullmatch(song["id"]):
        raise YouTubeError(tr("identifiant YouTube invalide"))
    workdir = pathlib.Path(workdir)

    def hook(d):
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        if total:
            progress(d.get("downloaded_bytes", 0), total)

    # QuickJS est embarqué (2 Mo) ; deno, s'il est installé, sert en développement.
    runtime = next(((name, path) for name, binary in (("quickjs", "qjs"), ("deno", "deno"))
                    if (path := find_tool(binary))), None)
    options = {
        # AAC en priorité : lu par l'iPod sans reconversion.
        "format": "bestaudio[acodec^=mp4a]/bestaudio[ext=m4a]",
        "outtmpl": str(workdir / "%(id)s.source.%(ext)s"), "noplaylist": True,
        "quiet": True, "noprogress": True, "progress_hooks": [hook], "fixup": "never",
        "ffmpeg_location": tool("ffmpeg"),
    }
    if runtime:
        options["js_runtimes"] = {runtime[0]: {"path": runtime[1]}}
    log(tr("Téléchargement : {artist} — {title}").format(artist=song['artiste'], title=song['titre']))
    for clients in CLIENTS:
        try:
            with YoutubeDL({**options, "extractor_args": {"youtube": {"player_client": clients}}}) as ydl:
                info = ydl.extract_info(f"https://music.youtube.com/watch?v={song['id']}")
                source = pathlib.Path(ydl.prepare_filename(info))
            break
        except DownloadError as e:
            if clients == CLIENTS[-1]:
                raise YouTubeError(tr("téléchargement impossible : {error}").format(error=e)) from e

    cover = None
    url = cover_url(song.get("vignettes"), 600)
    if url:
        try:
            cover = workdir / f"{song['id']}.jpg"
            cover.write_bytes(fetch(url))
        except Exception as e:
            log(tr("Pochette non récupérée : {error}").format(error=e))
            cover = None
    name = safe_name(song["titre"]).lstrip(".")[:150] or song["id"]
    folder = workdir / song["id"]
    folder.mkdir(exist_ok=True)
    out = folder / f"{name}.m4a"
    details = dict(_album_details(song))
    # Le jour exact vient de la vidéo ; on l'écarte s'il contredit l'année de l'album (réédition).
    day = full_date(info.get("release_date"))
    if day and day.startswith(details.get("date") or day[:4]):
        details["date"] = day
    tag(source, cover, {"title": song["titre"], "artist": song["artiste"],
                        "album": song["album"], **details}, out)
    return out
