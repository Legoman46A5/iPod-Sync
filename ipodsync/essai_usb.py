"""Essai de notre service usbmux sous Windows : lit l'iPod et écrit un compte rendu.

Aucun fichier de l'iPod n'est modifié ; la connexion y enregistre seulement l'appairage.
"""
import os
import platform
import traceback

from . import device, pilote, plateforme, winusb

CONSEIL = """
Si l'iPod n'a pas pu être ouvert directement :
- « erreur Windows 50 » : le filtre d'Apple est en place. Relancez l'installateur et cochez
  « Utiliser iPod Sync sans iTunes », l'iPod ayant déjà été branché au moins une fois ;
- « accès refusé » : fermez iTunes et Appareils Apple.
"""


def _trial(log):
    log(f"Windows {platform.version()}")
    found = winusb.find()
    log(f"{len(found)} iPod trouvé(s) sur WinUSB")
    if not found:
        log("Branchez l'iPod et vérifiez qu'il est déverrouillé.")
        return
    log(f"code produit {found[0][2]:04x}, numéro de série de {len(found[0][1])} caractères")
    if not pilote.actualiser(log):
        log("ÉCHEC" + CONSEIL)
        return
    with device.Device() as dev:
        log(f"connecté : iOS {dev.get_value(key='ProductVersion')}")
        afc = dev.afc()
        try:
            log(f"dossiers de l'iPod : {', '.join(sorted(afc.listdir('/')))}")
        finally:
            afc.close()
    log("RÉUSSI")


def main():
    folder = plateforme.data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    report = folder / "essai-usb.txt"
    with open(report, "w", encoding="utf-8") as out:
        def log(line):
            out.write(line + "\n")
            out.flush()

        try:
            _trial(log)
        except Exception:
            log("ÉCHEC\n" + traceback.format_exc())
    if plateforme.WINDOWS:
        os.startfile(report)
    return report
