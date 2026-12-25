"""Identification des formats trouvés dans une sauvegarde."""
import hashlib
import json
import pathlib
import sqlite3
import struct
import zlib


def parse_mhbd(data):
    """En-tête d'une iTunesDB / iTunesCDB (little-endian)."""
    if len(data) < 0x6C or data[:4] != b"mhbd":
        raise ValueError("en-tête mhbd absent")
    u32 = lambda o: struct.unpack_from("<I", data, o)[0]
    header_len = u32(4)
    if not 0x6C <= header_len <= len(data):
        raise ValueError(f"longueur d'en-tête invalide : {header_len}")
    out = {
        "header_len": header_len,
        "total_len": u32(8),
        "version": u32(0x10),
        "children": u32(0x14),
        "db_id": f"{struct.unpack_from('<Q', data, 0x18)[0]:016x}",
        "hashing_scheme": struct.unpack_from("<H", data, 0x30)[0],
        "hash58_present": any(data[0x58:0x6C]),
    }
    if header_len >= 0xA0:
        out["hash72"] = data[0x72:0xA0].hex()
        out["hash72_present"] = data[0x72:0x74] == b"\x01\x00"
    body = data[header_len:]
    out["compressed"] = body[:1] == b"\x78"
    if out["compressed"]:
        body = zlib.decompress(body)
        out["decompressed_len"] = len(body)
    out["first_chunk"] = body[:4].decode("latin-1")
    return out


def check_cbk(cbk, locations, header_len=46, block=1024):
    """Vérifie Locations.itdb.cbk : signature(46) + SHA1 maître + SHA1 par bloc."""
    master = cbk[header_len:header_len + 20]
    hashes = cbk[header_len + 20:]
    expected = b"".join(
        hashlib.sha1(locations[i:i + block]).digest()
        for i in range(0, len(locations), block))
    # On accepte les deux conventions pour le dernier bloc partiel.
    full = expected[: len(locations) // block * 20]
    return {
        "signature": cbk[:header_len].hex(),
        "blocks": len(hashes) // 20,
        "blocks_match": hashes in (expected, full),
        "master_match": hashlib.sha1(hashes).digest() == master,
    }


def sqlite_summary(path):
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
    try:
        tables = {}
        rows = con.execute(
            "select name, sql from sqlite_master where type='table' order by name").fetchall()
        for name, sql in rows:
            quoted = '"' + name.replace('"', '""') + '"'
            try:
                count = con.execute(f"select count(*) from {quoted}").fetchone()[0]
            except sqlite3.DatabaseError as e:
                count = f"illisible ({e})"
            tables[name] = {"rows": count, "sql": sql}
        return tables
    finally:
        con.close()


def analyze(backup_dir):
    root = pathlib.Path(backup_dir) / "fichiers"
    report = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        data = path.read_bytes()
        entry = {"size": len(data), "magic": data[:16].hex()}
        try:
            if data[:4] == b"mhbd":
                entry["format"] = "iTunesDB/CDB"
                entry.update(parse_mhbd(data))
            elif data.startswith(b"SQLite format 3\0"):
                entry["format"] = "SQLite"
                entry["tables"] = sqlite_summary(path)
            elif data[:4] == b"mhfd":
                entry["format"] = "ArtworkDB"
            elif data[:6] == b"HASHv0":
                entry["format"] = "HashInfo"
            elif data.startswith(b"bplist00") or data.lstrip().startswith(b"<?xml"):
                entry["format"] = "plist"
            elif path.name.endswith(".itdb.cbk"):
                entry["format"] = "cbk"
                loc = path.with_suffix("")
                if loc.exists():
                    entry.update(check_cbk(data, loc.read_bytes()))
            elif path.suffix.lower() == ".ithmb":
                entry["format"] = "ITHMB"
        except Exception as e:  # un fichier inattendu ne doit pas masquer les autres
            entry["error"] = f"{type(e).__name__}: {e}"
        report[str(path.relative_to(root))] = entry
    return report


def diff(a, b):
    load = lambda d: json.loads((pathlib.Path(d) / "manifeste.json").read_text(encoding="utf-8"))["copies"]
    old, new = load(a), load(b)
    return {
        "ajoutés": sorted(new.keys() - old.keys()),
        "supprimés": sorted(old.keys() - new.keys()),
        "modifiés": sorted(k for k in old.keys() & new.keys()
                           if old[k]["sha256"] != new[k]["sha256"]),
    }
