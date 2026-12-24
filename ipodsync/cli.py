"""Gestion et diagnostic. Les commandes de modification sauvegardent d'abord les bases de l'iPod."""
import argparse
import json
import sys

from . import analyze, artwork, backup, device, library, media, sync, youtube

INFO_KEYS = ("DeviceName", "ProductType", "ModelNumber", "RegionInfo", "ProductVersion",
             "BuildVersion", "HardwareModel", "CPUArchitecture", "UniqueDeviceID",
             "SerialNumber", "ActivationState")
# Identifiants masqués par défaut pour que la sortie puisse être partagée.
PRIVATE = ("UniqueDeviceID", "SerialNumber", "FairPlayGUID", "FairPlayID", "FairPlayCertificate")


def collect_info(dev):
    values = dev.get_value() or {}
    info = {k: values.get(k) for k in INFO_KEYS}
    info["disque"] = dev.get_value("com.apple.disk_usage")
    info["itunes"] = dev.get_value("com.apple.mobile.iTunes")
    return info


def dump(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False,
                     default=lambda o: o.hex() if isinstance(o, bytes) else str(o)))


def mask(obj):
    if not isinstance(obj, dict):
        return obj
    return {k: "(masqué)" if k in PRIVATE else mask(v) for k, v in obj.items()}


def probe(dev, root):
    """Ce service est-il disponible, et quels chemins clés existent ?"""
    base = "/var/mobile/Media" if root else ""
    try:
        with dev.afc(root) as afc:
            return {p: afc.listdir(base + p) if afc.exists(base + p) else None
                    for p in ("/", "/iTunes_Control", "/iTunes_Control/iTunes",
                              "/iTunes_Control/Device", "/iTunes_Control/Artwork", "/Purchases")}
    except device.DeviceError as e:
        return str(e)


def list_tracks(dev):
    snap = sync.snapshot(dev, thumbnails=False)
    for t in snap["morceaux"]:
        print(f"{t['pid']}  {t['artiste'] or '?'} — {t['titre']}  "
              f"[{t['album'] or ''}]  {int(t['duree_ms'] // 1000)} s  {t['chemin']}")
    print(f"{len(snap['morceaux'])} morceau(x)")
    for p in snap["listes"]:
        print(f"Liste « {p['nom']} » : {len(p['morceaux'])} morceau(x)")


EDITABLE = {"titre": "title", "artiste": "artist", "album": "album",
            "artiste-album": "album_artist", "compositeur": "composer", "genre": "genre",
            "annee": "year", "piste": "track_number", "disque": "disc_number"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ipodsync", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("info", help="identifier l'iPod")
    p.add_argument("--identifiants", action="store_true", help="afficher UDID et n° de série")
    sub.add_parser("sonder", help="tester AFC/AFC2 et lister les dossiers clés")
    p = sub.add_parser("ls", help="lister un dossier")
    p.add_argument("chemin")
    p.add_argument("--racine", action="store_true", help="utiliser AFC2")
    p = sub.add_parser("sauvegarder", help="copier les bases et métadonnées sur le Mac")
    p.add_argument("--dest", default="sauvegardes")
    p = sub.add_parser("analyser", help="identifier les formats d'une sauvegarde")
    p.add_argument("dossier")
    p = sub.add_parser("comparer", help="comparer deux sauvegardes")
    p.add_argument("avant")
    p.add_argument("apres")
    p = sub.add_parser("ajouter", help="ajouter des morceaux (conversion automatique si nécessaire)")
    p.add_argument("fichiers", nargs="+")
    p.add_argument("--pochette", help="image JPEG/PNG à appliquer aux morceaux ajoutés")
    p = sub.add_parser("pochette", help="changer la pochette de morceaux existants")
    p.add_argument("image")
    p.add_argument("pid", nargs="+", type=int)
    sub.add_parser("lister", help="lister les morceaux de l'iPod")
    p = sub.add_parser("supprimer", help="retirer des morceaux (identifiants de « lister »)")
    p.add_argument("pid", nargs="+", type=int)
    p = sub.add_parser("restaurer", help="remettre les bases d'une sauvegarde")
    p.add_argument("dossier")
    p = sub.add_parser("chercher", help="chercher dans le catalogue YouTube Music")
    p.add_argument("recherche")
    p = sub.add_parser("youtube", help="envoyer le premier résultat d'une recherche sur l'iPod")
    p.add_argument("recherche")
    p = sub.add_parser("modifier", help="modifier les métadonnées d'un morceau")
    p.add_argument("pid", type=int)
    for name in EDITABLE:
        p.add_argument(f"--{name}", type=int if name in ("annee", "piste", "disque") else str)
    p = sub.add_parser("exporter", help="copier des morceaux vers le Mac")
    p.add_argument("dest")
    p.add_argument("pid", nargs="+", type=int)
    p = sub.add_parser("liste", help="créer ou remplacer une liste de lecture")
    p.add_argument("nom")
    p.add_argument("pid", nargs="*", type=int)
    p.add_argument("--supprimer", action="store_true")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "analyser":
            dump(analyze.analyze(args.dossier))
        elif args.cmd == "comparer":
            dump(analyze.diff(args.avant, args.apres))
        elif args.cmd == "chercher":
            for s in youtube.search(args.recherche):
                print(f"{s['id']}  {s['artiste']} — {s['titre']}  [{s['album']}]  {s['duree']}")
        else:
            if not device.list_udids():
                raise device.DeviceError("aucun appareil iOS détecté en USB")
            with device.Device() as dev:
                if args.cmd == "info":
                    info = collect_info(dev)
                    if not args.identifiants:
                        info = mask(info)
                    dump(info)
                elif args.cmd == "sonder":
                    dump({"afc": probe(dev, False), "afc2": probe(dev, True)})
                elif args.cmd == "ls":
                    with dev.afc(args.racine) as afc:
                        for name in afc.listdir(args.chemin):
                            st = afc.stat(f"{args.chemin.rstrip('/')}/{name}")
                            print(f"{st.get('st_ifmt', '?')[2:]:4} {st.get('st_size', ''):>10}  {name}")
                elif args.cmd == "ajouter":
                    sync.add_files(dev, collect_info(dev), args.fichiers, cover=args.pochette)
                    print("Terminé. Vérifiez le résultat dans l'application Musique.")
                elif args.cmd == "pochette":
                    sync.set_cover(dev, collect_info(dev), args.image, args.pid)
                elif args.cmd == "supprimer":
                    sync.remove_tracks(dev, collect_info(dev), args.pid)
                elif args.cmd == "restaurer":
                    sync.restore(dev, args.dossier)
                elif args.cmd == "youtube":
                    results = youtube.search(args.recherche, limit=1)
                    if not results:
                        raise youtube.YouTubeError("aucun résultat")
                    sync.add_from_youtube(dev, collect_info(dev), results)
                elif args.cmd == "modifier":
                    changes = {field: getattr(args, name.replace("-", "_"))
                               for name, field in EDITABLE.items()
                               if getattr(args, name.replace("-", "_")) is not None}
                    sync.edit_track(dev, collect_info(dev), args.pid, changes)
                elif args.cmd == "exporter":
                    sync.export_tracks(dev, args.pid, args.dest)
                elif args.cmd == "liste":
                    if args.supprimer:
                        sync.delete_playlist(dev, collect_info(dev), args.nom)
                    else:
                        sync.save_playlist(dev, collect_info(dev), args.nom, args.pid)
                elif args.cmd == "lister":
                    list_tracks(dev)
                else:
                    with dev.afc() as afc:
                        dest = backup.backup(afc, args.dest, collect_info(dev))
                    print(f"Sauvegarde : {dest}")
    except (device.DeviceError, library.LibraryError, media.MediaError, artwork.ArtworkError, OSError, ValueError) as e:
        print(f"Erreur : {e}", file=sys.stderr)
        return 1
    return 0
