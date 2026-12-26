"""Moteur : modification d'une copie locale des bases « iTunes Library.itlp »."""
import dataclasses
import datetime
import hashlib
import pathlib
import random
import secrets
import sqlite3
import string
import time

from . import media
from .sortkey import sort_key, sort_section
from .i18n import tr

CF_EPOCH = 978307200  # 2001-01-01, origine des dates des bases SQLite de l'iPod
DB_FILES = ("Library.itdb", "Locations.itdb", "Dynamic.itdb", "Locations.itdb.cbk")
MUSIC_BASE = "iTunes_Control/Music"


def _released_stamp(day):
    """Date de l'iPod pour un jour AAAA-MM-JJ, à midi pour qu'aucun fuseau ne le décale."""
    moment = datetime.datetime.fromisoformat(f"{day}T12:00:00+00:00")
    return int(moment.timestamp()) - CF_EPOCH


def _released_day(stamp):
    if not stamp:
        return ""
    moment = datetime.datetime(2001, 1, 1) + datetime.timedelta(seconds=stamp)
    return moment.date().isoformat()


class LibraryError(Exception):
    pass


def new_pid():
    return secrets.randbits(63) | 1


def make_cbk(locations, previous):
    """Signature d'origine conservée telle quelle : on ne sait ici recalculer que les SHA-1.

    Si elle n'est pas nulle, on refuse plutôt que d'écrire une signature fausse.
    """
    if any(previous[:46]):
        raise LibraryError(tr("Locations.itdb.cbk porte une signature hash72 : écriture non gérée"))
    blocks = b"".join(hashlib.sha1(locations[i:i + 1024]).digest()
                      for i in range(0, len(locations), 1024))
    return bytes(46) + hashlib.sha1(blocks).digest() + blocks


class Library:
    def __init__(self, directory, postprocess):
        self.dir = pathlib.Path(directory)
        self.commands = postprocess
        self.db = sqlite3.connect(self.dir / "Library.itdb")
        self.db.create_function("iPhoneSortKey", 1, sort_key)
        self.db.create_function("iPhoneSortSection", 1, sort_section)
        for alias, name in (("loc", "Locations.itdb"), ("dyn", "Dynamic.itdb")):
            self.db.execute(f"attach database ? as {alias}", (str(self.dir / name),))

    def close(self):
        self.db.close()

    def _one(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        return row[0] if row else None

    def _insert(self, table, **values):
        cols = ",".join(values)
        marks = ",".join("?" * len(values))
        self.db.execute(f"insert into {table} ({cols}) values ({marks})", list(values.values()))

    def tracks(self):
        cur = self.db.execute(
            "select i.pid, i.title, i.artist, i.album, i.total_time_ms, l.location, l.file_size, "
            "i.artwork_cache_id, i.album_pid, i.album_artist "
            "from item i left join loc.location l on l.item_pid = i.pid "
            "order by i.artist_order, i.album_order, i.disc_number, i.track_number, i.title_order")
        keys = ("pid", "titre", "artiste", "album", "duree_ms", "chemin", "taille", "image",
                "album_pid", "artiste_album")
        return [dict(zip(keys, row)) for row in cur]

    def _primary_container(self, device_name, now):
        pid = self._one("select primary_container_pid from db_info")
        if pid:
            return pid
        pid = new_pid()
        self._insert("container", pid=pid, distinguished_kind=0, name=device_name, name_order=0,
                     parent_pid=0, media_kinds=1, date_created=now, date_modified=now,
                     is_hidden=1, smart_is_folder=0)
        self._insert("db_info", pid=new_pid(), primary_container_pid=pid)
        return pid

    def _named(self, table, name, column="name"):
        """pid d'un artiste / compositeur, créé au besoin ; 0 si nom vide."""
        if not name:
            return 0
        pid = self._one(f"select pid from {table} where {column} = ?", name)
        if pid is None:
            pid = new_pid()
            extra = {} if table == "composer" else {"kind": 2, "artwork_status": 0}
            self._insert(table, pid=pid, name=name, sort_name=name, **extra)
        return pid

    def _free_location(self, extension):
        for _ in range(1000):
            name = "".join(random.choices(string.ascii_uppercase, k=4))
            location = f"F{random.randrange(50):02d}/{name}{extension}"
            if not self._one(
                    "select 1 from loc.location where lower(location) = ?", location.lower()):
                return location
        raise LibraryError(tr("impossible de trouver un nom de fichier libre"))

    def is_duplicate(self, t):
        return self._one(
            "select 1 from item i join loc.location l on l.item_pid = i.pid "
            "where i.title = ? and ifnull(i.artist,'') = ? and ifnull(i.album,'') = ? "
            "and abs(i.total_time_ms - ?) < 1000",
            t.title, t.artist, t.album, t.duration_ms) is not None

    def add(self, t, device_name="iPod", pid=None, location=None):
        """Ajoute un morceau ; renvoie (pid, chemin relatif à iTunes_Control/Music)."""
        now = int(time.time()) - CF_EPOCH
        pid = pid or new_pid()
        container = self._primary_container(device_name, now)
        album_artist_name = t.album_artist or ("Artistes divers" if t.compilation else t.artist)
        artist_pid = self._named("item_artist", t.artist)
        album_artist_pid = self._named("album_artist", album_artist_name)
        composer_pid = self._named("composer", t.composer)

        album_pid = 0
        if t.album:
            album_pid = self._one("select pid from album where name = ? and artist_pid = ?",
                                  t.album, album_artist_pid)
            if album_pid is None:
                album_pid = new_pid()
                self._insert("album", pid=album_pid, kind=2, artwork_status=0, artwork_item_pid=0,
                             artist_pid=album_artist_pid, user_rating=0, name=t.album,
                             sort_name=t.album, all_compilations=t.compilation, season_number=0)

        genre_id = 0
        if t.genre:
            genre_id = self._one("select id from genre_map where genre = ?", t.genre)
            if genre_id is None:
                genre_id = 1 + (self._one("select max(id) from genre_map") or 0)
                self._insert("genre_map", id=genre_id, genre=t.genre, genre_order=0)

        text = lambda v: v or None
        self._insert(
            "item", pid=pid, media_kind=1, is_song=1, in_songs_collection=1, date_modified=now,
            year=t.year, is_compilation=t.compilation, remember_bookmark=0,
            exclude_from_shuffle=0, artwork_status=2, artwork_cache_id=0, start_time_ms=0,
            stop_time_ms=0, total_time_ms=t.duration_ms, track_number=t.track_number,
            track_count=t.track_count, disc_number=t.disc_number, disc_count=t.disc_count,
            bpm=0, relative_volume=0, genre_id=genre_id, album_pid=album_pid,
            artist_pid=artist_pid, album_artist_pid=album_artist_pid, composer_pid=composer_pid,
            title=t.title, artist=text(t.artist), album=text(t.album),
            album_artist=text(album_artist_name), composer=text(t.composer), sort_title=t.title,
            sort_artist=text(t.artist), sort_album=text(t.album),
            sort_album_artist=text(album_artist_name), sort_composer=text(t.composer),
            title_blank=0, artist_blank=int(not t.artist), album_blank=int(not t.album),
            album_artist_blank=int(not album_artist_name), composer_blank=int(not t.composer),
            grouping_blank=1)
        self._insert("avformat_info", item_pid=pid, sub_id=0, audio_format=t.audio_format,
                     duration=0, gapless_heuristic_info=0, gapless_encoding_delay=0,
                     gapless_encoding_drain=0, gapless_last_frame_resynch=0,
                     volume_normalization_energy=0)
        if t.released:
            # La ligne existe déjà pour un achat iTunes : seule la date change.
            self.db.execute("insert or ignore into store_info (item_pid) values (?)", (pid,))
            self.db.execute("update store_info set date_released = ? where item_pid = ?",
                            (_released_stamp(t.released), pid))
        order = self._one("select count(*) from item_to_container where container_pid = ?", container)
        self._insert("item_to_container", item_pid=pid, container_pid=container,
                     physical_order=order << 32)

        self.db.execute("insert or ignore into loc.base_location (id, path) values (1, ?)",
                        (MUSIC_BASE,))
        location = location or self._free_location(t.extension)
        self._insert("loc.location", item_pid=pid, sub_id=0, base_location_id=1,
                     location=location, date_created=now, file_size=t.size)
        if not self._one("select 1 from dyn.item_stats where item_pid = ?", pid):
            self._insert("dyn.item_stats", item_pid=pid)
        return pid, location

    def remove(self, pid, keep_stats=False):
        """Retire un morceau ; renvoie son chemin (ou None) pour suppression du fichier."""
        if not self._one("select 1 from item where pid = ?", pid):
            raise LibraryError(tr("aucun morceau avec l'identifiant {pid}").format(pid=pid))
        location = self._one("select location from loc.location where item_pid = ?", pid)
        targets = [("item", "pid"), ("avformat_info", "item_pid"), ("item_to_container", "item_pid"),
                   ("loc.location", "item_pid"), ("ext_item_view_membership", "item_pid")]
        if not keep_stats:
            targets += [("dyn.item_stats", "item_pid"), ("store_info", "item_pid")]
        for table, col in targets:
            self.db.execute(f"delete from {table} where {col} = ?", (pid,))
        for table, ref in (("album", "album_pid"), ("item_artist", "artist_pid"),
                           ("composer", "composer_pid")):
            self.db.execute(f"delete from {table} where pid not in (select {ref} from item)")
        self.db.execute("delete from genre_map where id not in (select genre_id from item)")
        self.db.execute("delete from album_artist where pid not in (select album_artist_pid from item)")
        return location

    def details(self, pid):
        """Métadonnées d'un morceau, au format attendu par add()."""
        row = self.db.execute(
            "select i.title, i.artist, i.album, i.album_artist, i.composer, g.genre, i.year, "
            "i.track_number, i.track_count, i.disc_number, i.disc_count, i.is_compilation, "
            "i.total_time_ms, l.file_size, l.location, a.audio_format from item i "
            "join loc.location l on l.item_pid = i.pid "
            "join avformat_info a on a.item_pid = i.pid "
            "left join genre_map g on g.id = i.genre_id where i.pid = ?", (pid,)).fetchone()
        if not row:
            raise LibraryError(tr("aucun morceau avec l'identifiant {pid}").format(pid=pid))
        text = [v or "" for v in row[:6]]
        location = row[14]
        return media.Track(
            pathlib.Path(location), *text, *[v or 0 for v in row[6:12]], int(row[12] or 0),
            row[13] or 0, pathlib.PurePosixPath(location).suffix, row[15],
            released=_released_day(self._one(
                "select date_released from store_info where item_pid = ?", pid)))

    def update(self, pid, changes):
        """Modifie les métadonnées en conservant identifiant, fichier, pochette et playlists."""
        old = self.details(pid)
        if old.album_artist in (old.artist, "Artistes divers"):
            old.album_artist = ""
        new = dataclasses.replace(old, **changes)
        image = self._one("select artwork_cache_id from item where pid = ?", pid)
        member = self.db.execute("select container_pid, physical_order from item_to_container "
                                 "where item_pid = ?", (pid,)).fetchall()
        created = self._one("select date_created from loc.location where item_pid = ?", pid)
        location = self.remove(pid, keep_stats=True)
        self.add(new, pid=pid, location=location)
        self.db.execute("update loc.location set date_created = ? where item_pid = ?", (created, pid))
        self.db.execute("delete from item_to_container where item_pid = ?", (pid,))
        for container, order in member:
            self._insert("item_to_container", item_pid=pid, container_pid=container,
                         physical_order=order)
        if image:
            self.set_artwork(pid, image)

    def playlists(self):
        """Listes visibles créées par l'utilisateur, avec leurs morceaux dans l'ordre."""
        rows = self.db.execute(
            "select pid, name from container where ifnull(is_hidden,0) = 0 "
            "and name not in ('On-The-Go', 'Liste Genius') "
            "and pid not in (select ifnull(primary_container_pid,0) from db_info) "
            "order by name").fetchall()
        return [{"pid": pid, "nom": name, "morceaux": [r[0] for r in self.db.execute(
            "select item_pid from item_to_container where container_pid = ? "
            "order by physical_order", (pid,))]} for pid, name in rows]

    def save_playlist(self, name, track_pids, device_name="iPod"):
        """Crée la liste `name` ou remplace son contenu."""
        now = int(time.time()) - CF_EPOCH
        self._primary_container(device_name, now)
        known = self.pids()
        if any(p not in known for p in track_pids):
            raise LibraryError(tr("la liste contient un identifiant inconnu"))
        pid = next((p["pid"] for p in self.playlists() if p["nom"] == name), None)
        if pid is None:
            pid = new_pid()
            self._insert("container", pid=pid, distinguished_kind=0, name=name,
                         name_order=self._one("select count(*) from container"), parent_pid=0,
                         media_kinds=1, date_created=now, date_modified=now, is_hidden=0,
                         smart_is_folder=0)
        self.db.execute("delete from item_to_container where container_pid = ?", (pid,))
        for rank, item in enumerate(track_pids):
            self._insert("item_to_container", item_pid=item, container_pid=pid,
                         physical_order=rank << 32)

    def delete_playlist(self, name):
        pid = next((p["pid"] for p in self.playlists() if p["nom"] == name), None)
        if pid is None:
            raise LibraryError(tr("aucune liste nommée {name}").format(name=name))
        self.db.execute("delete from item_to_container where container_pid = ?", (pid,))
        self.db.execute("delete from container where pid = ?", (pid,))

    def next_image_id(self, images, floor=100):
        used = [i["id"] for i in images] + [floor - 1]
        used.append(self._one("select max(artwork_cache_id) from item") or 0)
        return max(used) + 1

    def set_artwork(self, pid, image_id):
        """Associe une image (ou aucune si image_id vaut 0) à un morceau et à son album."""
        if not self._one("select 1 from item where pid = ?", pid):
            raise LibraryError(tr("aucun morceau avec l'identifiant {pid}").format(pid=pid))
        self.db.execute("update item set artwork_status = ?, artwork_cache_id = ? where pid = ?",
                        (1 if image_id else 2, image_id, pid))

    def refresh_album_artwork(self):
        self.db.execute(
                "update album set artwork_item_pid = ifnull((select item.pid from item "
                "where item.album_pid = album.pid and item.artwork_cache_id != 0 "
                "order by disc_number, track_number limit 1), 0)")
        self.db.execute("update album set artwork_status = artwork_item_pid != 0")

    def pids(self):
        return {row[0] for row in self.db.execute("select pid from item")}

    def artwork_ids(self):
        return {row[0] for row in self.db.execute(
            "select artwork_cache_id from item where artwork_cache_id != 0")}

    def first_using(self, image_id):
        return self._one("select pid from item where artwork_cache_id = ?", image_id)

    def album_images(self, pid):
        """Images déjà utilisées par les autres morceaux du même album."""
        return [r[0] for r in self.db.execute(
            "select distinct o.artwork_cache_id from item i join item o on o.album_pid = i.album_pid "
            "where i.pid = ? and i.album_pid != 0 and o.pid != i.pid and o.artwork_cache_id != 0",
            (pid,))]

    def finalize(self):
        """Reconstruit l'ordre de tri avec les requêtes fournies par l'iPod, puis signe."""
        sets = self.commands["UserVersionCommandSets"]
        names = sets[max(sets, key=int)]["Commands"]
        wanted = [n for n in names if "SortMap" in n or "SoryMap" in n]
        if not wanted:
            raise LibraryError(tr("l'iPod n'a pas fourni les commandes de tri attendues"))
        for name in wanted:
            self.db.execute(self.commands["SQLCommands"][name])
        self.db.commit()
        for schema in ("main", "loc", "dyn"):
            if self._one(f"pragma {schema}.integrity_check") != "ok":
                raise LibraryError(tr("base {schema} corrompue après modification").format(schema=schema))
        missing = self._one("select count(*) from item where pid not in "
                            "(select item_pid from loc.location)")
        if missing:
            raise LibraryError(tr("{number} morceau(x) sans emplacement").format(number=missing))
        cbk = self.dir / "Locations.itdb.cbk"
        cbk.write_bytes(make_cbk((self.dir / "Locations.itdb").read_bytes(), cbk.read_bytes()))
