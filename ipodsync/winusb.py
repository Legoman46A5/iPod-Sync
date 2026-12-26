"""Accès à l'interface de transfert de l'iPod par le pilote WinUSB de Microsoft (Windows seul)."""
import ctypes as C
import re
import uuid
from ctypes import wintypes as W

GENERIC_READ_WRITE = 0x80000000 | 0x40000000
SHARE_READ_WRITE = 3
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000  # exigé par WinUSB, même pour des appels bloquants
SHORT_PACKET_TERMINATE = 1
BULK = 2
# Interface « mux » de l'iPod touch 2G (1293) ; les autres appareils Apple restent à Apple.
MUX_INTERFACE = re.compile(r"USB\\VID_05AC&PID_(1293)&MI_[0-9A-F]{2}\\.*", re.I)


class PipeInfo(C.Structure):
    _fields_ = [("type", C.c_int), ("id", C.c_ubyte), ("packet_size", W.USHORT), ("interval", C.c_ubyte)]


class InterfaceDescriptor(C.Structure):
    _fields_ = [(name, C.c_ubyte) for name in (
        "length", "type", "number", "alternate", "endpoints", "cls", "subcls", "protocol", "index")]


class GUID(C.Structure):
    _fields_ = [("bytes", C.c_ubyte * 16)]


def _guid(text):
    return GUID((C.c_ubyte * 16)(*uuid.UUID(text).bytes_le))


def _candidates():
    """(identifiant Windows de l'interface, GUID d'accès) des interfaces Apple enregistrées."""
    import winreg

    base = r"SYSTEM\CurrentControlSet\Enum\USB"

    def children(key):
        return [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]

    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as usb:
        for hardware in children(usb):
            with winreg.OpenKey(usb, hardware) as key:
                for instance in children(key):
                    name = f"USB\\{hardware}\\{instance}"
                    if not MUX_INTERFACE.fullmatch(name):
                        continue
                    try:
                        with winreg.OpenKey(key, instance + r"\Device Parameters") as parameters:
                            for value in ("DeviceInterfaceGUIDs", "DeviceInterfaceGUID"):
                                try:
                                    guids = winreg.QueryValueEx(parameters, value)[0]
                                except OSError:
                                    continue
                                for guid in [guids] if isinstance(guids, str) else guids:
                                    yield name, guid
                    except OSError:
                        continue


def _serial(cfg, instance_id):
    """Numéro de série de l'iPod : il termine l'identifiant de l'appareil parent."""
    node, parent = W.DWORD(), W.DWORD()
    buffer = C.create_unicode_buffer(400)
    if (cfg.CM_Locate_DevNodeW(C.byref(node), instance_id, 0)
            or cfg.CM_Get_Parent(C.byref(parent), node, 0)
            or cfg.CM_Get_Device_IDW(parent, buffer, len(buffer), 0)):
        return None
    return buffer.value.rsplit("\\", 1)[-1].lower()


def find():
    """Les iPod branchés : (chemin à ouvrir, numéro de série, code produit)."""
    cfg = C.WinDLL("cfgmgr32")
    found = []
    for instance_id, guid in _candidates():
        buffer = C.create_unicode_buffer(2048)
        # 0 : uniquement les interfaces présentes en ce moment.
        if cfg.CM_Get_Device_Interface_ListW(C.byref(_guid(guid)), instance_id, buffer, len(buffer), 0):
            continue
        serial = _serial(cfg, instance_id)
        if buffer.value and serial:
            found.append((buffer.value, serial, int(MUX_INTERFACE.fullmatch(instance_id)[1], 16)))
    return found


class Transport:
    """Les deux tuyaux « bulk » de l'interface : lecture et écriture."""

    def __init__(self, path):
        self._kernel = C.WinDLL("kernel32", use_last_error=True)
        self._usb = C.WinDLL("winusb", use_last_error=True)
        self._kernel.CreateFileW.restype = W.HANDLE
        self._kernel.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD,
                                             W.DWORD, W.HANDLE]
        self._kernel.CloseHandle.argtypes = [W.HANDLE]
        handle, ulong, ubyte = C.c_void_p, W.ULONG, C.c_ubyte
        for name, args in {
            "WinUsb_Initialize": [W.HANDLE, C.POINTER(handle)],
            "WinUsb_Free": [handle],
            "WinUsb_QueryInterfaceSettings": [handle, ubyte, C.POINTER(InterfaceDescriptor)],
            "WinUsb_QueryPipe": [handle, ubyte, ubyte, C.POINTER(PipeInfo)],
            "WinUsb_SetPipePolicy": [handle, ubyte, ulong, ulong, C.c_void_p],
            "WinUsb_AbortPipe": [handle, ubyte],
            "WinUsb_ReadPipe": [handle, ubyte, C.c_void_p, ulong, C.POINTER(ulong), C.c_void_p],
            "WinUsb_WritePipe": [handle, ubyte, C.c_void_p, ulong, C.POINTER(ulong), C.c_void_p],
        }.items():
            function = getattr(self._usb, name)
            function.argtypes, function.restype = args, W.BOOL

        self._file = self._kernel.CreateFileW(path, GENERIC_READ_WRITE, SHARE_READ_WRITE, None,
                                              OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None)
        if self._file in (None, W.HANDLE(-1).value):
            self._fail("ouverture de l'iPod (le service d'Apple l'utilise peut-être)")
        self._handle = handle()
        if not self._usb.WinUsb_Initialize(self._file, C.byref(self._handle)):
            self._kernel.CloseHandle(self._file)
            self._fail("initialisation de WinUSB")
        self._in = self._out = None
        descriptor = InterfaceDescriptor()
        self._check(self._usb.WinUsb_QueryInterfaceSettings(self._handle, 0, C.byref(descriptor)),
                    "lecture de l'interface")
        self.description = (f"classe {descriptor.cls}, sous-classe {descriptor.subcls}, "
                            f"protocole {descriptor.protocol}")
        for index in range(descriptor.endpoints):
            pipe = PipeInfo()
            self._check(self._usb.WinUsb_QueryPipe(self._handle, 0, index, C.byref(pipe)),
                        "lecture des tuyaux")
            if pipe.type == BULK:
                if pipe.id & 0x80:
                    self._in = pipe.id
                else:
                    self._out = pipe.id
        if self._in is None or self._out is None:
            self.close()
            raise OSError(f"ce n'est pas l'interface de transfert ({self.description})")
        # Un envoi qui tombe juste sur la taille d'un paquet USB doit être suivi d'un paquet vide.
        enabled = C.c_ubyte(1)
        self._check(self._usb.WinUsb_SetPipePolicy(
            self._handle, self._out, SHORT_PACKET_TERMINATE, 1, C.byref(enabled)), "réglage du tuyau")
        self._buffer = C.create_string_buffer(1 << 16)

    def _fail(self, what):
        code = C.get_last_error()
        raise OSError(f"{what} : erreur Windows {code} ({C.FormatError(code).strip()})")

    def _check(self, ok, what):
        if not ok:
            self._fail(what)

    def read(self):
        size = W.ULONG()
        self._check(self._usb.WinUsb_ReadPipe(self._handle, self._in, self._buffer,
                                              len(self._buffer), C.byref(size), None), "lecture USB")
        return C.string_at(self._buffer, size.value)

    def write(self, data):
        size = W.ULONG()
        self._check(self._usb.WinUsb_WritePipe(self._handle, self._out, data, len(data),
                                               C.byref(size), None), "écriture USB")
        if size.value != len(data):
            raise OSError("écriture USB incomplète")

    def close(self):
        if self._handle:
            if self._in is not None:
                self._usb.WinUsb_AbortPipe(self._handle, self._in)
            self._usb.WinUsb_Free(self._handle)
            self._kernel.CloseHandle(self._file)
            self._handle = None
