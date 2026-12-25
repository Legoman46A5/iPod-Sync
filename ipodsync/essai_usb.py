"""Essai de notre service usbmux sous Windows : lit l'iPod et écrit un compte rendu.

Aucun fichier de l'iPod n'est modifié ; la connexion y enregistre seulement l'appairage.
"""
import os
import platform
import traceback

from . import device, plateforme, usbmux, winusb

CONSEIL = """
Si l'ouverture est refusée, le service d'Apple tient encore l'iPod. Fermez iTunes et
Appareils Apple, puis dans PowerShell ouvert en administrateur :
    Stop-Service "Apple Mobile Device Service"
    Stop-Process -Name AppleMobileDeviceProcess -ErrorAction SilentlyContinue
Pour revenir à iTunes ensuite : Start-Service "Apple Mobile Device Service", ou redémarrer le PC.
"""


def _trial(log):
    log(f"Windows {platform.version()}")
    found = winusb.find()
    log(f"{len(found)} iPod trouvé(s) sur WinUSB")
    if not found:
        log("Branchez l'iPod et vérifiez qu'il est déverrouillé.")
        return
    path, serial, product_id = found[0]
    log(f"code produit {product_id:04x}, numéro de série de {len(serial)} caractères")
    transport = winusb.Transport(path)
    log(f"interface ouverte : {transport.description}")
    mux = usbmux.MuxDevice(transport, serial, product_id, log=log)
    mux.start()
    server = usbmux.Server([mux], plateforme.data_dir() / "appairage", log=log)
    previous = os.environ.get("USBMUXD_SOCKET_ADDRESS")
    os.environ["USBMUXD_SOCKET_ADDRESS"] = server.address
    try:
        with device.Device() as dev:
            log(f"connecté : iOS {dev.get_value(key='ProductVersion')}")
            afc = dev.afc()
            try:
                log(f"dossiers de l'iPod : {', '.join(sorted(afc.listdir('/')))}")
            finally:
                afc.close()
        log("RÉUSSI")
    finally:
        if previous is None:
            del os.environ["USBMUXD_SOCKET_ADDRESS"]
        else:
            os.environ["USBMUXD_SOCKET_ADDRESS"] = previous
        server.close()
        mux.close()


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
            log("ÉCHEC\n" + traceback.format_exc() + CONSEIL)
    if plateforme.WINDOWS:
        os.startfile(report)
    return report
