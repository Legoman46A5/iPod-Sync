"""Accès USB à l'iPod via libimobiledevice (ctypes) : lockdown, AFC et AFC2."""
import contextlib
import ctypes as C
import ctypes.util
import glob
import os
import sys
import plistlib
import time

from .i18n import tr

_PREFIXES = ("/opt/homebrew/lib", "/usr/local/lib")

AFC_RDONLY, AFC_WRONLY = 1, 3
AFC_E_NOT_FOUND = 8
AFC_E_OP_WOULD_BLOCK = 19
AFC_LOCK_EX, AFC_LOCK_UN = 6, 12
LOCK_PATH = "/com.apple.itunes.lock_sync"
CHUNK = 1 << 20


class DeviceError(Exception):
    pass


class AFCError(DeviceError):
    def __init__(self, code, what):
        super().__init__(tr("erreur AFC {code} : {what}").format(code=code, what=what))
        self.code = code


def _load(name):
    bundled = getattr(sys, "_MEIPASS", None)  # bibliothèque embarquée dans l'application
    if sys.platform == "win32":
        # MSYS2 ajoute parfois un numéro : libplist-2.0-4.dll
        for folder in ([bundled] if bundled else []) + os.environ.get("PATH", "").split(os.pathsep):
            found = sorted(glob.glob(os.path.join(glob.escape(folder), f"lib{name}*.dll"))) if folder else []
            if found:
                return C.CDLL(os.path.abspath(found[0]))
    for prefix in ((bundled,) if bundled else ()) + _PREFIXES:
        path = os.path.join(prefix, f"lib{name}.dylib")
        if os.path.exists(path):
            return C.CDLL(path)
    found = ctypes.util.find_library(name)
    if found:
        return C.CDLL(found)
    raise DeviceError(tr("bibliothèque {name} introuvable (brew install libimobiledevice)").format(name=name))


_libs = None


def _lib():
    global _libs
    if _libs is None:
        if sys.platform == "win32":
            from . import pilote

            pilote.autoriser_ancien_tls()
        imd, pl = _load("imobiledevice-1.0"), _load("plist-2.0")
        P, PP, S = C.c_void_p, C.POINTER(C.c_void_p), C.c_char_p
        LIST = C.POINTER(C.POINTER(C.c_char_p))
        U32P, U64P = C.POINTER(C.c_uint32), C.POINTER(C.c_uint64)
        for fn, args in {
            "idevice_new": [PP, S],
            "idevice_free": [P],
            "idevice_get_device_list": [LIST, C.POINTER(C.c_int)],
            "idevice_device_list_free": [C.POINTER(C.c_char_p)],
            "lockdownd_client_new_with_handshake": [P, PP, S],
            "lockdownd_client_free": [P],
            "lockdownd_get_value": [P, S, S, PP],
            "lockdownd_start_service": [P, S, PP],
            "lockdownd_service_descriptor_free": [P],
            "afc_client_new": [P, P, PP],
            "afc_client_free": [P],
            "afc_read_directory": [P, S, LIST],
            "afc_get_file_info": [P, S, LIST],
            "afc_dictionary_free": [C.POINTER(C.c_char_p)],
            "afc_file_open": [P, S, C.c_int, U64P],
            "afc_file_read": [P, C.c_uint64, P, C.c_uint32, U32P],
            "afc_file_write": [P, C.c_uint64, P, C.c_uint32, U32P],
            "afc_file_close": [P, C.c_uint64],
            "afc_make_directory": [P, S],
            "afc_remove_path": [P, S],
            "afc_rename_path": [P, S, S],
            "afc_file_lock": [P, C.c_uint64, C.c_int],
            "np_client_new": [P, P, PP],
            "np_client_free": [P],
            "np_post_notification": [P, S],
        }.items():
            f = getattr(imd, fn)
            f.argtypes, f.restype = args, C.c_int
        pl.plist_to_xml.argtypes = [P, C.POINTER(C.c_void_p), U32P]
        pl.plist_free.argtypes = [P]
        pl.plist_mem_free.argtypes = [P]
        _libs = imd, pl
    return _libs


def _strings(arr):
    out, i = [], 0
    while arr and arr[i] is not None:
        out.append(arr[i].decode("utf-8", "surrogateescape"))
        i += 1
    return out


def _suivre_ipod():
    if sys.platform == "win32":
        from . import pilote

        pilote.actualiser()


def list_udids():
    imd, _ = _lib()
    _suivre_ipod()
    arr, n = C.POINTER(C.c_char_p)(), C.c_int()
    if imd.idevice_get_device_list(C.byref(arr), C.byref(n)) != 0:
        return []
    out = [arr[i].decode() for i in range(n.value)]
    imd.idevice_device_list_free(arr)
    return out


class Device:
    def __init__(self, udid=None):
        imd, _ = _lib()
        _suivre_ipod()
        self._dev, self._lock = C.c_void_p(), C.c_void_p()
        if imd.idevice_new(C.byref(self._dev), udid.encode() if udid else None):
            raise DeviceError(tr("aucun appareil iOS détecté en USB"))
        rc = imd.lockdownd_client_new_with_handshake(
            self._dev, C.byref(self._lock), b"ipodsync")
        if rc:
            imd.idevice_free(self._dev)
            raise DeviceError(tr("échec de la connexion lockdown/appairage (code {code})").format(code=rc))

    def close(self):
        imd, _ = _lib()
        if self._lock:
            imd.lockdownd_client_free(self._lock)
            imd.idevice_free(self._dev)
            self._lock = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def get_value(self, domain=None, key=None):
        imd, pl = _lib()
        node = C.c_void_p()
        enc = lambda s: s.encode() if s else None
        if imd.lockdownd_get_value(self._lock, enc(domain), enc(key), C.byref(node)) or not node:
            return None
        xml, n = C.c_void_p(), C.c_uint32()
        pl.plist_to_xml(node, C.byref(xml), C.byref(n))
        data = C.string_at(xml, n.value)
        pl.plist_mem_free(xml)
        pl.plist_free(node)
        return plistlib.loads(data)

    def afc(self, root=False):
        """AFC (limité à /var/mobile/Media) ou AFC2 (racine, appareil jailbreaké)."""
        imd, _ = _lib()
        name = b"com.apple.afc2" if root else b"com.apple.afc"
        svc, client = C.c_void_p(), C.c_void_p()
        rc = imd.lockdownd_start_service(self._lock, name, C.byref(svc))
        if rc:
            raise DeviceError(tr("service {name} indisponible (code {code})").format(name=name.decode(), code=rc))
        rc = imd.afc_client_new(self._dev, svc, C.byref(client))
        imd.lockdownd_service_descriptor_free(svc)
        if rc:
            raise AFCError(rc, name.decode())
        return AFC(client)

    def notify(self, name):
        imd, _ = _lib()
        svc, client = C.c_void_p(), C.c_void_p()
        rc = imd.lockdownd_start_service(
            self._lock, b"com.apple.mobile.notification_proxy", C.byref(svc))
        if rc:
            raise DeviceError(tr("notification_proxy indisponible (code {code})").format(code=rc))
        rc = imd.np_client_new(self._dev, svc, C.byref(client))
        imd.lockdownd_service_descriptor_free(svc)
        if rc or imd.np_post_notification(client, name.encode()):
            raise DeviceError(tr("notification {name} non envoyée").format(name=name))
        imd.np_client_free(client)

    @contextlib.contextmanager
    def sync_session(self, afc):
        """Prévient l'iPod qu'une synchro a lieu et prend le verrou, comme le fait iTunes."""
        self.notify("com.apple.itunes-mobdev.syncWillStart")
        try:
            with afc.locked(LOCK_PATH):
                self.notify("com.apple.itunes-mobdev.syncDidStart")
                yield
        finally:
            self.notify("com.apple.itunes-mobdev.syncDidFinish")


class AFC:
    def __init__(self, client):
        self._c = client

    def close(self):
        if self._c:
            _lib()[0].afc_client_free(self._c)
            self._c = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _call(self, fn, what, *args):
        rc = getattr(_lib()[0], fn)(self._c, *args)
        if rc:
            raise AFCError(rc, what)

    def _list(self, fn, path):
        arr = C.POINTER(C.c_char_p)()
        self._call(fn, path, path.encode("utf-8", "surrogateescape"), C.byref(arr))
        out = _strings(arr)
        _lib()[0].afc_dictionary_free(arr)
        return out

    def listdir(self, path):
        return sorted(n for n in self._list("afc_read_directory", path) if n not in (".", ".."))

    def stat(self, path):
        kv = self._list("afc_get_file_info", path)
        return dict(zip(kv[::2], kv[1::2]))

    def exists(self, path):
        try:
            self.stat(path)
            return True
        except AFCError as e:
            if e.code == AFC_E_NOT_FOUND:
                return False
            raise

    def isdir(self, info):
        return info.get("st_ifmt") == "S_IFDIR"

    def walk(self, top):
        """Produit (chemin, infos) ; les liens symboliques ne sont pas suivis."""
        for name in self.listdir(top):
            path = f"{top.rstrip('/')}/{name}"
            info = self.stat(path)
            yield path, info
            if self.isdir(info):
                yield from self.walk(path)

    def read_to(self, path, fileobj):
        handle = C.c_uint64()
        self._call("afc_file_open", path, path.encode(), AFC_RDONLY, C.byref(handle))
        buf, n, total = C.create_string_buffer(CHUNK), C.c_uint32(), 0
        try:
            while True:
                self._call("afc_file_read", path, handle, buf, CHUNK, C.byref(n))
                if not n.value:
                    return total
                fileobj.write(buf.raw[:n.value])
                total += n.value
        finally:
            _lib()[0].afc_file_close(self._c, handle)

    @contextlib.contextmanager
    def locked(self, path):
        handle = C.c_uint64()
        self._call("afc_file_open", path, path.encode(), AFC_WRONLY, C.byref(handle))
        try:
            for attempt in range(60):
                try:
                    self._call("afc_file_lock", path, handle, AFC_LOCK_EX)
                    break
                except AFCError as e:
                    if e.code != AFC_E_OP_WOULD_BLOCK:
                        raise
                    if attempt == 59:
                        raise DeviceError(tr("l'iPod reste occupé : débloquez-le, "
                                             "fermez Musique puis réessayez")) from e
                    time.sleep(0.5)
            try:
                yield
            finally:
                _lib()[0].afc_file_lock(self._c, handle, AFC_LOCK_UN)
        finally:
            _lib()[0].afc_file_close(self._c, handle)

    def write_from(self, fileobj, path, progress=None):
        handle = C.c_uint64()
        self._call("afc_file_open", path, path.encode(), AFC_WRONLY, C.byref(handle))
        total, n = 0, C.c_uint32()
        try:
            while chunk := fileobj.read(CHUNK):
                sent = 0
                while sent < len(chunk):
                    part = chunk[sent:]
                    self._call("afc_file_write", path, handle, part, len(part), C.byref(n))
                    if not n.value:
                        raise AFCError(-1, tr("écriture bloquée : {path}").format(path=path))
                    sent += n.value
                total += sent
                if progress:
                    progress(total)
        finally:
            self._call("afc_file_close", path, handle)
        return total

    def makedirs(self, path):
        self._call("afc_make_directory", path, path.encode())

    def remove(self, path):
        self._call("afc_remove_path", path, path.encode())

    def rename(self, src, dst):
        self._call("afc_rename_path", src, src.encode(), dst.encode())
