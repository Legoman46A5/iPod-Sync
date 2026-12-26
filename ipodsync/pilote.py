"""Windows : branche libimobiledevice sur notre service usbmux quand l'iPod est libre.

Si l'iPod ne peut pas être ouvert (filtre d'Apple en place, ou service d'Apple qui
le tient), libimobiledevice continue de passer par le service d'Apple.
"""
import os
import threading

from . import plateforme, usbmux, winusb

# iOS 4 ne parle que l'ancien TLS, qu'OpenSSL refuse sans ce réglage.
OPENSSL = """openssl_conf = init
[init]
ssl_conf = ssl
[ssl]
system_default = defaut
[defaut]
MinProtocol = TLSv1
CipherString = DEFAULT:@SECLEVEL=0
Options = UnsafeLegacyRenegotiation
"""

_VARIABLE = "USBMUXD_SOCKET_ADDRESS"
_lock = threading.Lock()
_mux = _server = _previous = None
_next_id = 1


def autoriser_ancien_tls():
    """À appeler avant de charger libimobiledevice."""
    import ssl

    # Python lit d'abord son propre réglage OpenSSL : les connexions Internet ne changent pas.
    ssl.create_default_context()
    path = plateforme.data_dir() / "openssl.cnf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(OPENSSL, encoding="ascii")
    os.environ["OPENSSL_CONF"] = str(path)


def actualiser(log=lambda *_: None):
    """Suit les branchements de l'iPod. Vrai si notre service le dessert."""
    global _mux, _server, _previous, _next_id
    with _lock:
        if _mux and _mux.alive:
            return True
        if _mux:  # débranché
            _mux.close()
            _mux = None
            _server.devices.clear()
            if _previous is None:
                os.environ.pop(_VARIABLE, None)
            else:
                os.environ[_VARIABLE] = _previous
        mux = None
        try:
            found = winusb.find()
            if not found:
                return False
            path, serial, product_id = found[0]
            transport = winusb.Transport(path)
            log(f"interface ouverte : {transport.description}")
            mux = usbmux.MuxDevice(transport, serial, product_id, device_id=_next_id, log=log)
            mux.start()
        except (OSError, usbmux.MuxError) as error:
            log(f"iPod non ouvert directement : {error}")
            if mux:
                mux.close()
            return False
        if not _server:
            _server = usbmux.Server([], plateforme.data_dir() / "appairage", log=log)
        _server.devices[mux.id] = mux
        _mux, _next_id = mux, _next_id + 1
        _previous = os.environ.get(_VARIABLE)
        os.environ[_VARIABLE] = _server.address
        return True
