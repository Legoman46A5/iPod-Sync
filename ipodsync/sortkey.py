"""Portage des fonctions SQL iPhoneSortKey / iPhoneSortSection (libgpod, itdb_sqlite.c, LGPL).

Approximation : la vraie fonction n'existe que sur l'appareil. Les accents sont
repliés (é -> e) avant le calcul, ce que libgpod ne fait pas.
"""
import unicodedata

_PUNCT = {":": b"\x07\xd8", "-": b"\x07\x90", ",": b"\x07\xb2", ".": b"\x08\x51", "'": b"\x07\x31"}


def sort_key(value):
    if value is None:
        return b"\x31\x01\x01\x00"
    folded = "".join(c for c in unicodedata.normalize("NFKD", str(value))
                     if not unicodedata.combining(c)).upper()
    if not folded:
        return b"\x31\x01\x01\x00"
    body, weights, word = bytearray(), bytearray(), 0
    for ch in folded:
        word += 1
        if ch.isascii() and ch.isalnum():
            body.append((2 * ord(ch) - 0x55) & 0xFF)
        elif ch == " ":
            body.append(0x06)
            weights += bytes((0x8F, (0x86 - (word - 1)) & 0xFF))
            word = 0
        else:
            body += _PUNCT.get(ch, b"\x07\x90")
    weights += bytes((0x8F, (3 + word) & 0xFF))
    return b"\x30" + bytes(body) + bytes((1, (len(folded) + 4) & 0xFF, 1)) + bytes(weights) + b"\x00"


def sort_section(key):
    if isinstance(key, bytes) and len(key) > 1 and key[0] == 0x30 and 0x2D <= key[1] <= 0x5F:
        return (key[1] - 0x2D) // 2
    return 26
