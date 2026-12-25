"""Notre service usbmux face à un faux iPod : le port 7 renvoie ce qu'il reçoit."""
import os
import plistlib
import queue
import socket
import struct
import tempfile
import unittest

from ipodsync import usbmux


class FakeIPod:
    """Transport USB qui se comporte comme un iPod, en découpant ses réponses."""

    def __init__(self, version=2):
        self.version, self.inbox, self.chunks = version, queue.Queue(), []
        self.ports = {}

    def write(self, packet):
        protocol, length = struct.unpack_from(">II", packet)
        assert length == len(packet)
        if protocol == usbmux.PROTO_VERSION:
            body = struct.pack(">III", self.version, 0, 0)
            self.inbox.put(struct.pack(">II", 0, 8 + len(body)) + body)
        elif protocol == usbmux.PROTO_TCP:
            body = packet[8 if self.version < 2 else 16:]
            sport, dport, seq, ack, _, flags, *_ = usbmux.TCP.unpack_from(body)
            data = body[usbmux.TCP.size:]
            state = self.ports.setdefault((sport, dport), [0, 0])
            if flags == usbmux.SYN:
                if dport != 7:
                    return self._tcp(dport, sport, 0, seq + 1, usbmux.RST)
                self._tcp(dport, sport, 0, seq + 1, usbmux.SYN | usbmux.ACK)
                state[0] = 1
            elif data:
                self._tcp(dport, sport, state[0], seq + len(data), usbmux.ACK, data)
                state[0] += len(data)

    def _tcp(self, sport, dport, seq, ack, flags, data=b""):
        body = usbmux.TCP.pack(sport, dport, seq, ack, 5 << 4, flags, 512, 0, 0) + data
        if self.version < 2:
            packet = struct.pack(">II", 6, 8 + len(body)) + body
        else:
            packet = struct.pack(">IIIHH", 6, 16 + len(body), usbmux.MAGIC, 0, 0) + body
        for start in range(0, len(packet), 4096):
            self.inbox.put(packet[start:start + 4096])

    def read(self):
        chunk = self.inbox.get()
        if chunk is None:
            raise OSError("débranché")
        return chunk

    def close(self):
        self.inbox.put(None)


class UsbmuxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def serve(self, version=2):
        mux = usbmux.MuxDevice(FakeIPod(version), "a" * 40, 0x1293)
        mux.start()
        server = usbmux.Server([mux], self.tmp.name)
        self.addCleanup(mux.close)
        self.addCleanup(server.close)
        return server

    def open(self, server):
        host, port = server.address.split(":")
        sock = socket.create_connection((host, int(port)), timeout=10)
        self.addCleanup(sock.close)
        return sock

    def ask(self, sock, **request):
        body = plistlib.dumps(request)
        sock.sendall(usbmux.HEADER.pack(16 + len(body), 1, 8, 5) + body)
        length, _, _, tag = usbmux.HEADER.unpack(usbmux._read_exactly(sock, 16))
        self.assertEqual(tag, 5)
        return plistlib.loads(usbmux._read_exactly(sock, length - 16))

    def test_device_list_and_pair_records(self):
        server = self.serve()
        sock = self.open(server)
        listed = self.ask(sock, MessageType="ListDevices")["DeviceList"]
        self.assertEqual(listed[0]["Properties"]["SerialNumber"], "a" * 40)
        self.assertEqual(self.ask(sock, MessageType="ReadPairRecord", PairRecordID="ab-1")["Number"], 2)
        self.ask(sock, MessageType="SavePairRecord", PairRecordID="ab-1", PairRecordData=b"x")
        self.assertEqual(self.ask(sock, MessageType="ReadPairRecord", PairRecordID="ab-1"),
                         {"PairRecordData": b"x"})

    def test_data_goes_both_ways(self):
        for version in (1, 2):
            with self.subTest(version=version):
                sock = self.open(self.serve(version))
                answer = self.ask(sock, MessageType="Connect", DeviceID=1,
                                  PortNumber=socket.htons(7))
                self.assertEqual(answer["Number"], 0)
                data = os.urandom(300_000)
                sock.sendall(data)
                self.assertEqual(usbmux._read_exactly(sock, len(data)), data)

    def test_refused_port(self):
        sock = self.open(self.serve())
        answer = self.ask(sock, MessageType="Connect", DeviceID=1, PortNumber=socket.htons(8))
        self.assertEqual(answer["Number"], usbmux.REFUSED)


if __name__ == "__main__":
    unittest.main()
