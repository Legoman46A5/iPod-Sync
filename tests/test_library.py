import pathlib
import plistlib
import sqlite3
import subprocess
import tempfile
import unittest

from ipodsync import analyze, library, media, sync
from ipodsync.sortkey import sort_key, sort_section

FIX = pathlib.Path(__file__).parent / "fixtures"


def make_dbs(d):
    for name in ("Library", "Locations", "Dynamic"):
        con = sqlite3.connect(d / f"{name}.itdb")
        con.create_function("iPhoneSortKey", 1, sort_key)
        con.create_function("iPhoneSortSection", 1, sort_section)
        con.executescript((FIX / f"{name}.sql").read_text(encoding="utf-8"))
        con.close()
    (d / "Locations.itdb.cbk").write_bytes(bytes(46))


def track(title, artist="Été", album="Album", **kw):
    base = dict(path=pathlib.Path("x.mp3"), title=title, artist=artist, album=album,
                album_artist="", composer="C", genre="Pop", year=2000, track_number=1,
                track_count=2, disc_number=1, disc_count=1, compilation=0, duration_ms=1000,
                size=10, extension=".mp3", audio_format=301)
    base.update(kw)
    return media.Track(**base)


class LibraryTests(unittest.TestCase):
    def test_release_date(self):
        stored = "select date_released from store_info where item_pid = ?"
        pid, _ = self.lib.add(track("Daté", released="2013-05-17"))
        self.assertEqual(self.lib.details(pid).released, "2013-05-17")
        self.lib.update(pid, {"title": "Renommé"})
        self.assertEqual(self.lib.details(pid).released, "2013-05-17")
        self.lib.remove(pid)
        self.assertIsNone(self.lib._one(stored, pid))
        self.assertEqual(media.full_date("20130517"), "2013-05-17")
        self.assertEqual(media.full_date("2013"), "")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        make_dbs(self.dir)
        self.lib = library.Library(self.dir, plistlib.loads((FIX / "postprocess.plist").read_bytes()))

    def tearDown(self):
        self.lib.close()
        self.tmp.cleanup()

    def q(self, sql):
        return self.lib.db.execute(sql).fetchall()

    def test_add_orders_and_signs(self):
        self.lib.add(track("Zèbre"))
        self.lib.add(track("Abeille", track_number=2))
        self.lib.finalize()
        self.assertEqual(self.q("select title from item order by title_order"),
                         [("Abeille",), ("Zèbre",)])
        self.assertEqual(self.q("select title_order_section from item order by title_order"),
                         [(0,), (25,)])
        self.assertEqual(self.q("select count(*) from album"), [(1,)])
        self.assertEqual(self.q("select count(*) from db_info"), [(1,)])
        self.assertEqual(self.q("select count(*) from item where album_order is null "
                                "or artist_order is null or genre_order is null"), [(0,)])
        self.assertTrue(self.lib.is_duplicate(track("Zèbre")))
        res = analyze.check_cbk((self.dir / "Locations.itdb.cbk").read_bytes(),
                                (self.dir / "Locations.itdb").read_bytes())
        self.assertTrue(res["blocks_match"] and res["master_match"])

    def test_remove_cleans_orphans(self):
        self.lib.add(track("Un"))
        self.lib.finalize()
        pid = self.lib.tracks()[0]["pid"]
        self.assertTrue(self.lib.remove(pid).endswith(".mp3"))
        self.lib.finalize()
        for table in ("item", "album", "item_artist", "album_artist", "composer",
                      "genre_map", "avformat_info", "loc.location", "dyn.item_stats"):
            self.assertEqual(self.q(f"select count(*) from {table}"), [(0,)], table)

    def test_artwork_links_and_prune(self):
        a, _ = self.lib.add(track("Un"))
        b, _ = self.lib.add(track("Deux", track_number=2))
        image = self.dir / "c.png"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=64x64",
                        "-frames:v", "1", str(image)], check=True)
        art = sync.Art(b"", self.dir)
        art.add(self.lib, a, image)
        art.add(self.lib, b, image)
        self.lib.refresh_album_artwork()
        self.lib.finalize()
        self.assertEqual(len(art.images), 1)
        self.assertEqual(self.q("select artwork_status, artwork_item_pid from album"), [(1, a)])
        self.lib.remove(a)
        self.assertEqual(art.prune(self.lib), [])
        self.assertEqual(art.images[0]["song_id"], b)
        self.lib.remove(b)
        self.assertEqual(len(art.prune(self.lib)), 5)

    def test_edit_keeps_identity_and_playlists(self):
        a, location = self.lib.add(track("Un"))
        b, _ = self.lib.add(track("Deux", track_number=2))
        self.lib.set_artwork(a, 100)
        self.lib.save_playlist("Ma liste", [b, a])
        self.lib.update(a, {"title": "Nouveau", "artist": "Autre"})
        self.lib.finalize()
        t = next(t for t in self.lib.tracks() if t["pid"] == a)
        self.assertEqual((t["titre"], t["artiste"], t["chemin"], t["image"]),
                         ("Nouveau", "Autre", location, 100))
        self.assertEqual(self.lib.playlists()[0]["morceaux"], [b, a])
        self.assertEqual(self.lib.details(a).album_artist, "Autre")
        self.lib.delete_playlist("Ma liste")
        self.assertEqual(self.lib.playlists(), [])
        self.assertEqual(len(self.lib.tracks()), 2)

    def test_conversion_to_alac(self):
        wav = self.dir / "son.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1",
                        "-ar", "96000", str(wav)], check=True)
        t = media.prepare(wav, self.dir)
        self.assertEqual((t.title, t.extension), ("son", ".m4a"))
        self.assertTrue(wav.exists())

    def test_refuses_signed_cbk(self):
        with self.assertRaises(library.LibraryError):
            library.make_cbk(b"x", b"\x01\x00" + bytes(44))


class PushTests(unittest.TestCase):
    def test_restores_originals_on_failure(self):
        class Flaky:
            def __init__(self):
                self.files, self.renames = {}, 0

            def write_from(self, f, p):
                self.files[p] = f.read()
                return len(self.files[p])

            def read_to(self, p, f):
                return f.write(self.files[p])

            def rename(self, a, b):
                self.renames += 1
                if self.renames == 3:
                    raise IOError("câble débranché")
                self.files[b] = self.files.pop(a)

        afc = Flaky()
        old = {n: b"old" for n in library.DB_FILES}
        with self.assertRaises(IOError):
            sync.push_databases(afc, {n: b"new" for n in library.DB_FILES}, old,
                                log=lambda *_: None)
        self.assertEqual({afc.files[f"{sync.ITLP}/{n}"] for n in library.DB_FILES}, {b"old"})


if __name__ == "__main__":
    unittest.main()
