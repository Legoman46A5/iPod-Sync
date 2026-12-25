"""Ce que contient l'iPod vu de l'application : albums, doublons, place nécessaire."""
import re
import unicodedata

RESERVE = 50_000_000  # marge que l'envoi laisse toujours libre


def _key(text):
    text = unicodedata.normalize("NFKD", text or "").casefold()
    return "".join(c for c in text if c.isalnum())


def _names(artists):
    return {_key(a) for a in re.split(r",|&", artists or "")} - {""}


def seconds(duration):
    """« 4:54 » ou « 1:02:03 » en secondes ; 0 si inconnu."""
    total = 0
    for part in (duration or "").split(":"):
        if not part.isdigit():
            return 0
        total = total * 60 + int(part)
    return total


def matches(song, tracks, same_album=False):
    """Morceaux de l'iPod correspondant à un résultat du catalogue."""
    title, names, length = _key(song["titre"]), _names(song["artiste"]), seconds(song["duree"])
    return [t for t in tracks
            if _key(t["titre"]) == title and names & _names(t["artiste"])
            and (not length or abs(t["duree_ms"] / 1000 - length) <= 5)
            and (not same_album or _key(t["album"]) == _key(song["album"]))]


def mark(item, tracks):
    """Texte de la colonne « iPod » pour un résultat du catalogue."""
    if item["type"] == "song":
        return "✓" if matches(item, tracks) else ""
    if item["type"] != "album":
        return ""
    title = _key(item["titre"])
    number = sum(_key(t["album"]) == title and
                 (not item["artiste"] or bool(_names(item["artiste"]) & _names(t["artiste"])))
                 for t in tracks)
    return f"✓ {number}" if number else ""


def albums(tracks):
    """Regroupe par album ; les morceaux sans album sont réunis par artiste."""
    groups = {}
    for t in tracks:
        key = t["album_pid"] or ("", t["artiste"])
        groups.setdefault(key, []).append(t)
    out = []
    for members in groups.values():
        first = members[0]
        out.append({
            "album": first["album"] or "",
            "artiste": first["artiste_album"] or first["artiste"] or "",
            "morceaux": len(members),
            "duree_ms": sum(t["duree_ms"] for t in members),
            "image": next((t["image"] for t in members if t["image"]), 0),
            "pids": [t["pid"] for t in members]})
    return sorted(out, key=lambda a: (_key(a["artiste"]), _key(a["album"])))


def estimate_bytes(songs):
    """Place approximative : AAC à 128 kbit/s et pochettes (4 minutes si durée inconnue)."""
    return sum((seconds(s["duree"]) or 240) * 16_500 + 400_000 for s in songs)
