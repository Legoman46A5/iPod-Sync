"""ArtworkDB et fichiers .ithmb (structure reprise de libgpod, LGPL ; formats lus sur l'iPod).

Little-endian. Arborescence : mhfd > mhsd1(mhli > mhii > mhod2 > mhni > mhod3),
mhsd2(mhla), mhsd3(mhlf > mhif).
Un fichier F<format>_<image>.ithmb par image et par format : rien à compacter à la suppression.
"""
import struct
import subprocess

from .media import tool
from .plateforme import NO_WINDOW
from .i18n import tr

# FormatId : (côté, ordre récursif « PixelOrder 1 », marge annoncée, non appliquée)
FORMATS = {3001: (256, True, 1), 3002: (128, True, 1), 3005: (320, False, 0),
           3006: (55, False, 0), 3007: (88, False, 0)}
ARTWORK_DIR = "/iTunes_Control/Artwork"


class ArtworkError(Exception):
    pass


def stride_pixels(side):
    """Largeur d'une ligne, alignée sur 16 octets (8 pixels)."""
    return (side + 7) // 8 * 8


def _decode(image_path, side):
    """RGB24 carré de côté `side`, recadré au centre."""
    vf = f"scale={side}:{side}:force_original_aspect_ratio=increase:flags=lanczos,crop={side}:{side}"
    run = subprocess.run(
        [tool("ffmpeg"), "-v", "error", "-i", str(image_path), "-map", "0:v:0", "-frames:v", "1",
         "-vf", vf, "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, **NO_WINDOW)
    if run.returncode or len(run.stdout) != side * side * 3:
        # La raison donnée par ffmpeg : sans elle, l'échec est indéchiffrable.
        reason = run.stderr.decode(errors="replace").strip()[-400:]
        raise ArtworkError(tr("image illisible : {path}").format(path=image_path)
                           + f"\n(code {run.returncode}, {len(run.stdout)} octets) {reason}")
    return run.stdout


def _morton(x, y):
    """Rang dans l'ordre récursif haut-gauche, bas-gauche, haut-droite, bas-droite."""
    out = 0
    for bit in range(16):
        out |= ((y >> bit) & 1) << (2 * bit) | ((x >> bit) & 1) << (2 * bit + 1)
    return out


def pack(rgb, format_id):
    """Convertit du RGB24 en RGB555 petit-boutiste, disposé comme attendu."""
    side, recursive, _ = FORMATS[format_id]
    width = side if recursive else stride_pixels(side)
    out = bytearray(width * side * 2)
    for y in range(side):
        for x in range(side):
            r, g, b = rgb[(y * side + x) * 3:(y * side + x) * 3 + 3]
            value = 0x8000 | (r >> 3) << 10 | (g >> 3) << 5 | b >> 3
            index = _morton(x, y) if recursive else y * width + x
            struct.pack_into("<H", out, index * 2, value)
    return bytes(out)


def render(image_path):
    """{format_id: octets} pour toutes les tailles attendues."""
    return {fid: pack(_decode(image_path, side), fid) for fid, (side, _, _) in FORMATS.items()}


def ithmb_name(format_id, image_id):
    return f"F{format_id}_{image_id}.ithmb"


def _chunk(tag, header_len, fields, children=b"", count_or_total=None):
    """En-tête de `header_len` octets : tag, header_len, total_len, champs, zéros."""
    total = header_len + len(children) if count_or_total is None else count_or_total
    head = tag + struct.pack("<II", header_len, total) + fields
    return head.ljust(header_len, b"\0") + children


def _mhni(format_id, image_id, size):
    side = FORMATS[format_id][0]
    name = (":" + ithmb_name(format_id, image_id)).encode("utf-16-le")
    padding = -(0x24 + len(name)) % 4
    mhod3 = (b"mhod" + struct.pack("<IIhbbIIIbbhI", 0x18, 0x24 + len(name) + padding, 3, 0,
                                   padding, 0, 0, len(name), 2, 0, 0, 0) + name + bytes(padding))
    fields = struct.pack("<IIIIhhhh", 1, format_id, 0, size, 0, 0, side, side)
    return _chunk(b"mhni", 0x4C, fields, mhod3)


def _mhii(image):
    children = b""
    for fid, size in sorted(image["formats"].items()):
        mhni = _mhni(fid, image["id"], size)
        children += _chunk(b"mhod", 0x18, struct.pack("<hhII", 2, 0, 0, 0), mhni)
    fields = struct.pack("<IIqIIIIII", len(image["formats"]), image["id"], image["song_id"],
                         0, 0, 0, 0, 0, image["source_size"])
    return _chunk(b"mhii", 0x98, fields, children)


def packed_size(format_id):
    side, recursive, _ = FORMATS[format_id]
    return (side if recursive else stride_pixels(side)) * side * 2


def build_db(images, minimum_next=100):
    """images : [{id, song_id, source_size, formats: {format_id: taille}}]."""
    def listing(tag, items, count):
        # Les listes mhli/mhla/mhlf portent leur nombre d'éléments à la place de total_len.
        return _chunk(tag, 0x5C, b"", items, count_or_total=count)

    def mhsd(index, content):
        return _chunk(b"mhsd", 0x60, struct.pack("<hh", index, 0), content)

    mhli = listing(b"mhli", b"".join(_mhii(i) for i in images), len(images))
    mhifs = b"".join(
        _chunk(b"mhif", 0x7C, struct.pack("<III", 0, fid, packed_size(fid)))
        for fid in sorted(FORMATS))
    body = mhsd(1, mhli) + mhsd(2, listing(b"mhla", b"", 0)) + mhsd(3, listing(b"mhlf", mhifs, len(FORMATS)))
    following = max([minimum_next] + [i["id"] + 1 for i in images])
    fields = struct.pack("<IIIIIqqBBBB", 0, 2, 3, 0, following, 0, 0, 2, 0, 0, 0)
    return _chunk(b"mhfd", 0x84, fields, body)


def next_id(data):
    """Prochain identifiant d'image noté dans le mhfd (jamais réutiliser un ancien)."""
    return struct.unpack_from("<I", data, 28)[0] if data[:4] == b"mhfd" else 100


def parse_db(data):
    """Relit une ArtworkDB et renvoie la même structure que build_db attend."""
    def head(off, tag):
        if data[off:off + 4] != tag:
            raise ArtworkError(tr("ArtworkDB : {tag} attendu à l'offset {offset}").format(tag=tag.decode(), offset=off))
        return struct.unpack_from("<II", data, off + 4)

    if not data:
        return []
    header_len, _ = head(0, b"mhfd")
    sd_len, _ = head(header_len, b"mhsd")
    li = header_len + sd_len
    li_len, count = head(li, b"mhli")
    off, images = li + li_len, []
    for _ in range(count):
        ii_len, ii_total = head(off, b"mhii")
        children, image_id, song_id = struct.unpack_from("<IIq", data, off + 12)
        source_size = struct.unpack_from("<I", data, off + 48)[0]
        child, formats = off + ii_len, {}
        for _ in range(children):
            od_len, od_total = head(child, b"mhod")
            head(child + od_len, b"mhni")
            fid, _, size = struct.unpack_from("<III", data, child + od_len + 16)
            formats[fid] = size
            child += od_total
        images.append({"id": image_id, "song_id": song_id, "source_size": source_size,
                       "formats": formats})
        off += ii_total
    return images
