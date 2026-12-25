"""Notre service usbmux : il remplace celui d'Apple entre libimobiledevice et l'iPod.

Deux moitiés :
- MuxDevice parle à l'iPod par USB (des connexions TCP simplifiées dans des paquets « mux ») ;
- Server parle à libimobiledevice sur 127.0.0.1, avec le protocole du service d'Apple.

Le transport USB est un objet avec read() -> bytes, write(bytes) et close().
Protocole repris du projet libre usbmuxd (libimobiledevice/usbmuxd).
"""
import pathlib
import plistlib
import re
import socket
import struct
import threading
import uuid

PROTO_VERSION, PROTO_CONTROL, PROTO_SETUP, PROTO_TCP = 0, 1, 2, 6
MAGIC = 0xFEEDFACE
SYN, RST, ACK = 0x02, 0x04, 0x10
TCP = struct.Struct(">HHIIBBHHH")
MTU = 3 * 16384
MAX_PAYLOAD = MTU - 16 - TCP.size
WINDOW = 131072
MAX_PACKET = 1 << 17

PLIST_MESSAGE = 8
HEADER = struct.Struct("<IIII")  # longueur, version, type, étiquette
OK, BADCOMMAND, BADDEV, REFUSED, NOENT = 0, 1, 2, 3, 2


class MuxError(Exception):
    pass


class Connection:
    """Une connexion TCP vers un port de l'iPod."""

    def __init__(self, device, sport, dport):
        self.device, self.sport, self.dport = device, sport, dport
        self.tx_seq = self.tx_ack = 0
        self.peer_ack = self.peer_window = 0
        self.state = "connecting"
        self.buffer = bytearray()
        self.changed = threading.Condition()

    def _send(self, flags, data=b""):
        header = TCP.pack(self.sport, self.dport, self.tx_seq, self.tx_ack,
                          (TCP.size // 4) << 4, flags, WINDOW >> 8, 0, 0)
        self.device._send(PROTO_TCP, header + data)

    def _room(self):
        return self.peer_window - ((self.tx_seq - self.peer_ack) & 0xFFFFFFFF)

    def send(self, data):
        view = memoryview(data)
        while view:
            with self.changed:
                if not self.changed.wait_for(lambda: self.state != "open" or self._room() > 0, 30):
                    raise MuxError("l'iPod n'accepte plus de données")
                if self.state != "open":
                    raise MuxError("connexion fermée par l'iPod")
                size = min(len(view), MAX_PAYLOAD, self._room())
                self._send(ACK, bytes(view[:size]))
                self.tx_seq = (self.tx_seq + size) & 0xFFFFFFFF
            view = view[size:]

    def recv(self):
        """Les données reçues ; b"" quand la connexion est fermée."""
        with self.changed:
            self.changed.wait_for(lambda: self.buffer or self.state != "open")
            data = bytes(self.buffer)
            self.buffer.clear()
            # La place libérée est annoncée à l'iPod.
            if data and self.state == "open":
                self._send(ACK)
            return data

    def close(self):
        with self.changed:
            if self.state in ("open", "connecting"):
                try:
                    self._send(RST)
                except OSError:
                    pass
            self.state = "closed"
            self.changed.notify_all()
        self.device._forget(self)

    def _received(self, seq, ack, flags, window, payload):
        with self.changed:
            self.peer_ack, self.peer_window = ack, window << 8
            if self.state == "connecting":
                if flags == SYN | ACK:
                    self.tx_seq = (self.tx_seq + 1) & 0xFFFFFFFF
                    self.tx_ack = (seq + 1) & 0xFFFFFFFF
                    self._send(ACK)
                    self.state = "open"
                else:
                    self.state = "refused"
            elif self.state == "open":
                if flags & RST or flags != ACK:
                    self.state = "closed"
                elif payload:
                    self.buffer += payload
                    self.tx_ack = (self.tx_ack + len(payload)) & 0xFFFFFFFF
                    self._send(ACK)
            self.changed.notify_all()


class MuxDevice:
    """L'iPod, vu à travers son interface USB de transfert."""

    def __init__(self, transport, serial, product_id, device_id=1, log=lambda *_: None):
        self.transport, self.serial, self.product_id = transport, serial, product_id
        self.id, self.log = device_id, log
        self.version = 0
        self.tx_seq, self.rx_seq = 0, 0xFFFF
        self._connections, self._next_port = {}, 1
        self._lock = threading.RLock()
        self._ready = threading.Event()
        self.alive = True

    def start(self, timeout=10):
        threading.Thread(target=self._read_loop, daemon=True).start()
        self._send(PROTO_VERSION, struct.pack(">III", 2, 0, 0))
        if not self._ready.wait(timeout) or not self.alive:
            raise MuxError("l'iPod ne répond pas à la demande de version")

    def _send(self, protocol, body):
        with self._lock:
            if self.version < 2:
                packet = struct.pack(">II", protocol, 8 + len(body)) + body
            else:
                if protocol == PROTO_SETUP:
                    self.tx_seq, self.rx_seq = 0, 0xFFFF
                packet = struct.pack(">IIIHH", protocol, 16 + len(body), MAGIC,
                                     self.tx_seq, self.rx_seq) + body
                self.tx_seq = (self.tx_seq + 1) & 0xFFFF
            self.transport.write(packet)

    def _read_loop(self):
        pending = bytearray()
        try:
            while self.alive:
                chunk = self.transport.read()
                pending += chunk
                # Un paquet peut arriver en plusieurs lectures, ou plusieurs en une.
                while len(pending) >= 8:
                    protocol, length = struct.unpack_from(">II", pending)
                    if not 8 <= length <= MAX_PACKET:
                        self.log(f"paquet illisible (longueur {length}), ignoré")
                        pending.clear()
                        break
                    if len(pending) < length:
                        break
                    packet = bytes(pending[:length])
                    del pending[:length]
                    self._packet(protocol, packet)
        except (OSError, MuxError) as error:
            if self.alive:
                self.log(f"lecture USB interrompue : {error}")
        self._stop()

    def _packet(self, protocol, packet):
        size = 8 if self.version < 2 else 16
        if self.version >= 2 and len(packet) >= 16:
            self.rx_seq = struct.unpack_from(">H", packet, 14)[0]
        body = packet[size:]
        if protocol == PROTO_VERSION and len(body) >= 8 and not self._ready.is_set():
            major = struct.unpack_from(">I", body)[0]
            if major not in (1, 2):
                raise MuxError(f"version usbmux inconnue : {major}")
            self.version = major
            self.log(f"iPod joint, protocole usbmux {major}")
            if major >= 2:
                self._send(PROTO_SETUP, b"\x07")
            self._ready.set()
        elif protocol == PROTO_CONTROL and body:
            self.log(f"message de l'iPod : {body[1:].decode(errors='replace')}")
        elif protocol == PROTO_TCP and len(body) >= TCP.size:
            sport, dport, seq, ack, _off, flags, window, _sum, _urg = TCP.unpack_from(body)
            connection = self._connections.get((dport, sport))
            if connection:
                connection._received(seq, ack, flags, window, body[TCP.size:])
            elif not flags & RST:
                self._send(PROTO_TCP, TCP.pack(dport, sport, 0, seq, 5 << 4, RST, 0, 0, 0))

    def connect(self, port, timeout=10):
        with self._lock:
            connection = Connection(self, self._next_port, port)
            self._next_port = self._next_port % 0xFFFF + 1
            self._connections[connection.sport, port] = connection
        connection._send(SYN)
        with connection.changed:
            connection.changed.wait_for(lambda: connection.state != "connecting", timeout)
        if connection.state != "open":
            connection.close()
            raise MuxError(f"port {port} refusé par l'iPod")
        return connection

    def _forget(self, connection):
        self._connections.pop((connection.sport, connection.dport), None)

    def _stop(self):
        self.alive = False
        self._ready.set()
        for connection in list(self._connections.values()):
            with connection.changed:
                connection.state = "closed"
                connection.changed.notify_all()

    def close(self):
        for connection in list(self._connections.values()):
            connection.close()
        self.alive = False
        self.transport.close()


def _read_exactly(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError
        data += chunk
    return bytes(data)


class Server:
    """Répond à libimobiledevice sur 127.0.0.1 à la place du service d'Apple."""

    def __init__(self, devices, records_dir, log=lambda *_: None):
        self.devices = {d.id: d for d in devices}
        self.records = pathlib.Path(records_dir)
        self.log = log
        self._socket = socket.create_server(("127.0.0.1", 0))
        self.address = f"127.0.0.1:{self._socket.getsockname()[1]}"
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self):
        self._socket.close()

    def _accept(self):
        while True:
            try:
                client = self._socket.accept()[0]
            except OSError:
                return
            threading.Thread(target=self._serve, args=(client,), daemon=True).start()

    def _serve(self, client):
        with client:
            try:
                while True:
                    length, _version, kind, tag = HEADER.unpack(_read_exactly(client, HEADER.size))
                    if kind != PLIST_MESSAGE or not HEADER.size <= length <= 1 << 20:
                        return
                    request = plistlib.loads(_read_exactly(client, length - HEADER.size))
                    if request.get("MessageType") == "Connect":
                        return self._connect(client, tag, request)
                    self._reply(client, tag, self._answer(request))
                    if request.get("MessageType") == "Listen":
                        for device in self.devices.values():
                            self._reply(client, 0, self._attached(device))
            except (EOFError, OSError, ValueError, plistlib.InvalidFileException):
                pass

    @staticmethod
    def _reply(client, tag, answer):
        body = plistlib.dumps(answer)
        client.sendall(HEADER.pack(HEADER.size + len(body), 1, PLIST_MESSAGE, tag) + body)

    @staticmethod
    def _result(number):
        return {"MessageType": "Result", "Number": number}

    @staticmethod
    def _attached(device):
        properties = {"ConnectionType": "USB", "DeviceID": device.id, "LocationID": 0,
                      "ProductID": device.product_id, "SerialNumber": device.serial}
        return {"MessageType": "Attached", "DeviceID": device.id, "Properties": properties}

    def _record(self, name):
        if not re.fullmatch(r"[0-9A-Za-z-]+", str(name)):
            raise ValueError(f"identifiant d'appairage refusé : {name!r}")
        return self.records / f"{name}.plist"

    def _buid(self):
        path = self.records / "identifiant.txt"
        if not path.is_file():
            self.records.mkdir(parents=True, exist_ok=True)
            path.write_text(str(uuid.uuid4()).upper(), encoding="ascii")
        return path.read_text(encoding="ascii").strip()

    def _answer(self, request):
        kind = request.get("MessageType")
        self.log(f"demande : {kind}")
        if kind == "ListDevices":
            return {"DeviceList": [self._attached(d) for d in self.devices.values() if d.alive]}
        if kind == "Listen":
            return self._result(OK)
        if kind == "ReadBUID":
            return {"BUID": self._buid()}
        if kind in ("ReadPairRecord", "SavePairRecord", "DeletePairRecord"):
            path = self._record(request.get("PairRecordID"))
            if kind == "SavePairRecord":
                self.records.mkdir(parents=True, exist_ok=True)
                path.write_bytes(request["PairRecordData"])
            elif not path.is_file():
                return self._result(NOENT)
            elif kind == "ReadPairRecord":
                return {"PairRecordData": path.read_bytes()}
            else:
                path.unlink()
            return self._result(OK)
        return self._result(BADCOMMAND)

    def _connect(self, client, tag, request):
        device = self.devices.get(request.get("DeviceID"))
        if not device or not device.alive:
            return self._reply(client, tag, self._result(BADDEV))
        # Le numéro de port arrive avec ses deux octets inversés.
        port = socket.ntohs(request["PortNumber"])
        try:
            connection = device.connect(port)
        except (MuxError, OSError) as error:
            self.log(str(error))
            return self._reply(client, tag, self._result(REFUSED))
        self._reply(client, tag, self._result(OK))

        def upload():
            try:
                while data := client.recv(MAX_PAYLOAD):
                    connection.send(data)
            except (OSError, MuxError):
                pass
            connection.close()

        threading.Thread(target=upload, daemon=True).start()
        try:
            while data := connection.recv():
                client.sendall(data)
        finally:
            connection.close()
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
