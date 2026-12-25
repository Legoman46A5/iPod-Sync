"""Transaction sur l'iPod : sauvegarde, modification locale, envoi, vérification."""
import hashlib
import io
import os
import pathlib
import shutil
import sys
import tempfile

from . import artwork, backup, media, youtube
from .library import DB_FILES, MUSIC_BASE, Library
from .i18n import tr

ITLP = "/iTunes_Control/iTunes/iTunes Library.itlp"
BACKUPS = (pathlib.Path.home() / "Library/Application Support/iPodSync/sauvegardes"
           if getattr(sys, "frozen", False) else "sauvegardes")
POSTPROCESS = "com.apple.mobile.iTunes.SQLMusicLibraryPostProcessCommands"


def _read(afc, path):
    buf = io.BytesIO()
    afc.read_to(path, buf)
    return buf.getvalue()


def _put_verified(afc, data, path):
    afc.write_from(io.BytesIO(data), path)
    if _read(afc, path) != data:
        raise IOError(tr("relecture différente après écriture : {path}").format(path=path))


def push_databases(afc, files, originals, log=print):
    """Écrit à côté, vérifie, puis renomme. Restaure les originaux en cas d'échec."""
    try:
        for name in DB_FILES:
            _put_verified(afc, files[name], f"{ITLP}/{name}.new")
        for name in DB_FILES:
            afc.rename(f"{ITLP}/{name}.new", f"{ITLP}/{name}")
    except BaseException:
        log(tr("Échec : restauration des bases d'origine…"))
        for name in DB_FILES:
            _put_verified(afc, originals[name], f"{ITLP}/{name}")
        raise


ARTDB = f"{artwork.ARTWORK_DIR}/ArtworkDB"


class Art:
    """ArtworkDB en mémoire : images existantes, nouvelles images à envoyer."""

    def __init__(self, data, workdir, fetch=None):
        self.images, self.dir, self.new, self.dirty = artwork.parse_db(data), workdir, {}, False
        self.next, self._fetch, self._seen = artwork.next_id(data), fetch, {}

    def add(self, lib, pid, source):
        packed = artwork.render(source)
        key = hashlib.sha256(packed[3005]).hexdigest()
        image_id = self._seen.get(key) or self._same_as_album(lib, pid, packed[3005])
        if image_id is None:
            image_id = lib.next_image_id(self.images, self.next)
            self.next = image_id + 1
            for fid, data in packed.items():
                name = artwork.ithmb_name(fid, image_id)
                (self.dir / name).write_bytes(data)
                self.new[f"{artwork.ARTWORK_DIR}/{name}"] = self.dir / name
            self.images.append({"id": image_id, "song_id": pid,
                                "source_size": os.path.getsize(source),
                                "formats": {f: len(d) for f, d in packed.items()}})
            self._seen[key] = image_id
        lib.set_artwork(pid, image_id)
        self.dirty = True

    def _same_as_album(self, lib, pid, wanted):
        """Réutilise une image déjà sur l'iPod pour le même album."""
        for image_id in lib.album_images(pid):
            name = artwork.ithmb_name(3005, image_id)
            if self._fetch and self._fetch(name) == wanted:
                return image_id
        return None

    def prune(self, lib):
        """Retire les images que plus aucun morceau n'utilise ; renvoie leurs fichiers."""
        used, pids, gone, keep = lib.artwork_ids(), lib.pids(), [], []
        for image in self.images:
            if image["id"] in used:
                if image["song_id"] not in pids:
                    image["song_id"] = lib.first_using(image["id"])
                    self.dirty = True
                keep.append(image)
            else:
                gone += [f"{artwork.ARTWORK_DIR}/{artwork.ithmb_name(f, image['id'])}"
                         for f in image["formats"]]
                self.dirty = True
        self.images = keep
        return gone


def transaction(dev, info, change, log=print, progress=lambda done, total: None,
                force=False):
    """change(lib, art) -> (fichiers à envoyer {distant: local}, fichiers à effacer)."""
    commands = dev.get_value(POSTPROCESS)
    if not commands:
        raise IOError(tr("l'iPod n'a pas renvoyé ses commandes SQL"))
    with dev.afc() as afc, dev.sync_session(afc), tempfile.TemporaryDirectory() as tmp:
        for name in DB_FILES:
            for suffix in ("-wal", "-journal"):
                if afc.exists(f"{ITLP}/{name}{suffix}"):
                    raise IOError(tr("{file} présent : fermez Musique et redémarrez l'iPod").format(file=name + suffix))
        saved = backup.backup(afc, BACKUPS, info, log=lambda *_: None, full=False)
        log(tr("Sauvegarde : {path}").format(path=saved))
        work = pathlib.Path(tmp)
        for name in DB_FILES:
            shutil.copy(saved / "fichiers" / ITLP.lstrip("/") / name, work / name)
        originals = {n: (work / n).read_bytes() for n in DB_FILES}

        old_art = _read(afc, ARTDB) if afc.exists(ARTDB) else b""
        def fetch(name):
            path = f"{artwork.ARTWORK_DIR}/{name}"
            return _read(afc, path) if afc.exists(path) else None

        art = Art(old_art, work, fetch)

        lib = Library(work, commands)
        try:
            uploads, removals = change(lib, art)
            removals = removals + art.prune(lib)
            if not (uploads or removals or art.dirty or force):
                return
            if art.dirty:
                lib.refresh_album_artwork()
                (work / "ArtworkDB").write_bytes(artwork.build_db(art.images, art.next))
                uploads = {**uploads, **art.new}
            lib.finalize()
        finally:
            lib.close()

        sent = []
        try:
            total = sum(local.stat().st_size for local in uploads.values())
            done = 0
            for remote, local in uploads.items():
                afc.makedirs(remote.rsplit("/", 1)[0])
                log(tr("Envoi de {name}…").format(name=local.name))
                sent.append(remote)
                with open(local, "rb") as f:
                    size = afc.write_from(f, remote, lambda n: progress(done + n, total))
                done += size
                if int(afc.stat(remote)["st_size"]) != size:
                    raise IOError(tr("taille incorrecte sur l'iPod : {path}").format(path=remote))
            if art.dirty:
                afc.makedirs(artwork.ARTWORK_DIR)
                _put_verified(afc, (work / "ArtworkDB").read_bytes(), ARTDB)
            push_databases(afc, {n: (work / n).read_bytes() for n in DB_FILES}, originals, log)
        except BaseException:
            if art.dirty:
                if old_art:
                    _put_verified(afc, old_art, ARTDB)
                elif afc.exists(ARTDB):
                    afc.remove(ARTDB)
            for remote in sent:
                if afc.exists(remote):
                    afc.remove(remote)
            raise
        for remote in removals:  # seulement après que la base ne les référence plus
            if afc.exists(remote):
                afc.remove(remote)


def add_files(dev, info, paths, log=print, cover=None, progress=lambda done, total: None):
    with tempfile.TemporaryDirectory() as converted:
        tracks = []  # tout préparer avant de toucher à l'iPod
        for p in paths:
            log(tr("Analyse de {name}…").format(name=pathlib.Path(p).name))
            tracks.append(media.prepare(p, converted))
        need = sum(t.size for t in tracks)
        free = (info.get("disque") or {}).get("AmountDataAvailable", 0)
        if need > free - 50_000_000:
            raise IOError(tr("espace insuffisant sur l'iPod : {need} Mo à envoyer, {free} Mo libres").format(need=f"{need / 1e6:.0f}", free=f"{free / 1e6:.0f}"))

        def change(lib, art):
            uploads = {}
            for t in tracks:
                if lib.is_duplicate(t):
                    log(tr("Déjà présent, ignoré : {title}").format(title=t.title))
                    continue
                pid, location = lib.add(t, info.get("DeviceName") or "iPod")
                uploads[f"/{MUSIC_BASE}/{location}"] = t.path
                source = cover or (t.path if t.has_cover else None)
                if source:
                    art.add(lib, pid, source)
            return uploads, []

        transaction(dev, info, change, log, progress)


def add_from_youtube(dev, info, songs, log=print, progress=lambda done, total: None):
    """Télécharge puis ajoute ; l'iPod n'est modifié qu'une fois tout téléchargé."""
    with tempfile.TemporaryDirectory() as tmp:
        paths = [youtube.download(s, tmp, log, progress) for s in songs]
        add_files(dev, info, paths, log, progress=progress)


def edit_track(dev, info, pid, changes, log=print):
    def change(lib, art):
        lib.update(pid, changes)
        art.dirty = bool(art.images)
        return {}, []

    transaction(dev, info, change, log, force=True)


def save_playlist(dev, info, name, pids, log=print):
    def change(lib, art):
        lib.save_playlist(name, pids, info.get("DeviceName") or "iPod")
        return {}, []

    transaction(dev, info, change, log, force=True)


def delete_playlist(dev, info, name, log=print):
    def change(lib, art):
        lib.delete_playlist(name)
        return {}, []

    transaction(dev, info, change, log, force=True)


def export_tracks(dev, pids, dest, log=print, progress=lambda done, total: None):
    """Copie des morceaux vers le Mac sans rien modifier sur l'iPod."""
    dest = pathlib.Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    snap = snapshot(dev, thumbnails=False)
    wanted = [t for t in snap["morceaux"] if t["pid"] in set(pids)]
    with dev.afc() as afc:
        for n, t in enumerate(wanted):
            name = " - ".join(x for x in (t["artiste"], t["titre"]) if x)
            name = name.replace("/", "_").replace(":", "_").lstrip(".")[:180] or str(t["pid"])
            suffix = pathlib.PurePosixPath(t["chemin"]).suffix
            out, k = dest / (name + suffix), 2
            while out.exists():
                out, k = dest / f"{name} ({k}){suffix}", k + 1
            with open(out, "xb") as f:
                afc.read_to(f"/{MUSIC_BASE}/{t['chemin']}", f)
            log(tr("Exporté : {name}").format(name=out.name))
            progress(n + 1, len(wanted))


def snapshot(dev, thumbnails=True):
    """Morceaux, listes et vignettes (RGB555 de 88×88) lus sur l'iPod."""
    with dev.afc() as afc, tempfile.TemporaryDirectory() as tmp:
        for name in DB_FILES:
            (pathlib.Path(tmp) / name).write_bytes(_read(afc, f"{ITLP}/{name}"))
        lib = Library(tmp, {})
        try:
            out = {"morceaux": lib.tracks(), "listes": lib.playlists(), "vignettes": {}}
        finally:
            lib.close()
        if thumbnails:
            for image_id in {t["image"] for t in out["morceaux"] if t["image"]}:
                path = f"{artwork.ARTWORK_DIR}/{artwork.ithmb_name(3007, image_id)}"
                if afc.exists(path):
                    out["vignettes"][image_id] = _read(afc, path)
    return out


def remove_tracks(dev, info, pids, log=print):
    def change(lib, art):
        removed = [lib.remove(pid) for pid in pids]
        return {}, [f"/{MUSIC_BASE}/{loc}" for loc in removed if loc]

    transaction(dev, info, change, log)


def set_cover(dev, info, image, pids, log=print):
    def change(lib, art):
        for pid in pids:
            art.add(lib, pid, image)
        return {}, []

    transaction(dev, info, change, log)


def restore(dev, saved, log=print):
    """Remet les bases et pochettes d'une sauvegarde. Les fichiers audio ne sont pas touchés."""
    root = pathlib.Path(saved) / "fichiers"
    src = root / ITLP.lstrip("/")
    files = {n: (src / n).read_bytes() for n in DB_FILES}
    art = sorted((root / artwork.ARTWORK_DIR.lstrip("/")).glob("*"))
    with dev.afc() as afc, dev.sync_session(afc):
        current = {n: _read(afc, f"{ITLP}/{n}") for n in DB_FILES}
        if art:
            afc.makedirs(artwork.ARTWORK_DIR)
            for f in art:
                _put_verified(afc, f.read_bytes(), f"{artwork.ARTWORK_DIR}/{f.name}")
        push_databases(afc, files, current, log)
    log(tr("Sauvegarde restaurée."))
