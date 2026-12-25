"""Sauvegarde en lecture seule des bases et métadonnées de l'iPod."""
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil

from .i18n import tr

# Dossiers copiés intégralement ; l'audio (Music) est seulement inventorié.
METADATA_DIRS = ("/iTunes_Control/iTunes", "/iTunes_Control/Device", "/iTunes_Control/Artwork")
INVENTORY_DIRS = ("/iTunes_Control", "/Purchases")


def _previous(dest_root):
    """Fichiers de la dernière sauvegarde complète, avec leur taille et date sur l'iPod."""
    for old in sorted(pathlib.Path(dest_root).glob("2*"), reverse=True):
        try:
            data = json.loads((old / "manifeste.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        stats = {e["chemin"]: (e.get("st_size"), e.get("st_mtime")) for e in data["inventaire"]}
        return old, data["copies"], stats
    return None, {}, {}


KEEP = 20
STAMP = re.compile(r"\d{8}-\d{6}-\d{6}")


def prune(dest_root, keep=KEEP):
    """Efface les sauvegardes complètes au-delà des `keep` plus récentes.

    Seuls les dossiers nommés par date et munis d'un manifeste sont concernés.
    """
    done = sorted((d for d in pathlib.Path(dest_root).iterdir()
                   if STAMP.fullmatch(d.name) and not d.is_symlink()
                   and (d / "manifeste.json").is_file()), reverse=True)
    for old in done[keep:]:
        shutil.rmtree(old)
    return len(done[keep:])


def backup(afc, dest_root, info, log=print, full=True):
    """full=False : sans l'inventaire des fichiers audio, trop long à parcourir avant chaque envoi."""
    old, old_copies, old_stats = _previous(dest_root)
    pathlib.Path(dest_root).mkdir(parents=True, exist_ok=True)
    while True:
        # L'horloge de Windows avance par paliers : deux sauvegardes rapprochées
        # peuvent recevoir le même horodatage, on attend alors le suivant.
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        dest = pathlib.Path(dest_root) / stamp
        try:
            dest.mkdir()
            break
        except FileExistsError:
            pass
    files = dest / "fichiers"
    files.mkdir()
    manifest = {"date": stamp, "appareil": info, "inventaire": [], "copies": {}}

    for top in INVENTORY_DIRS if full else METADATA_DIRS:
        if not afc.exists(top):
            continue
        for path, st in afc.walk(top):
            manifest["inventaire"].append({"chemin": path, **st})
            if st.get("st_ifmt") != "S_IFREG":
                continue
            if not any(path.startswith(d + "/") for d in METADATA_DIRS):
                continue
            out = files / path.lstrip("/")
            if ".." in pathlib.PurePosixPath(path).parts:
                raise ValueError(tr("chemin suspect sur l'appareil : {path}").format(path=path))
            out.parent.mkdir(parents=True, exist_ok=True)
            # Une image .ithmb inchangée est reliée à la sauvegarde précédente, sans relecture.
            if (path.endswith(".ithmb") and path in old_copies
                    and old_stats.get(path) == (st["st_size"], st.get("st_mtime"))):
                source = old / "fichiers" / path.lstrip("/")
                if source.is_file() and source.stat().st_size == int(st["st_size"]):
                    os.link(source, out)
                    manifest["copies"][path] = old_copies[path]
                    continue
            with open(out, "wb") as f:
                size = afc.read_to(path, f)
            if size != int(st["st_size"]):
                raise IOError(tr("copie incomplète de {path} : {size} / {total}").format(path=path, size=size, total=st['st_size']))
            digest = hashlib.sha256(out.read_bytes()).hexdigest()
            manifest["copies"][path] = {"taille": size, "sha256": digest}
            log(f"  {path} ({size} o)")

    (dest / "manifeste.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False, default=repr), encoding="utf-8")
    prune(dest_root)
    return dest
