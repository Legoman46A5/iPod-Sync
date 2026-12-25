import unittest

from ipodsync import collection


def on_ipod(pid, title, artist="Michael Jackson", album="Thriller", album_pid=1, ms=294_000):
    return {"pid": pid, "titre": title, "artiste": artist, "album": album, "album_pid": album_pid,
            "artiste_album": "", "duree_ms": ms, "image": 0}


def result(title, artist="Michael Jackson", album="Thriller", duration="4:54"):
    return {"type": "song", "titre": title, "artiste": artist, "album": album, "duree": duration}


class CollectionTests(unittest.TestCase):
    def test_duplicates_ignore_accents_but_not_versions(self):
        tracks = [on_ipod(1, "Été indien")]
        self.assertTrue(collection.matches(result("ete INDIEN"), tracks))
        self.assertFalse(collection.matches(result("Été indien (Remix)"), tracks))
        self.assertFalse(collection.matches(result("Été indien", duration="13:41"), tracks))
        self.assertFalse(collection.matches(result("Été indien", "Autre"), tracks))
        self.assertFalse(collection.matches(result("Été indien", album="Best of"), tracks,
                                            same_album=True))

    def test_album_mark_counts_tracks(self):
        item = {"type": "album", "titre": "Thriller", "artiste": "Michael Jackson"}
        self.assertEqual(collection.mark(item, [on_ipod(1, "A"), on_ipod(2, "B")]), "✓ 2")
        self.assertEqual(collection.mark(item, []), "")

    def test_albums_group_tracks(self):
        groups = collection.albums([
            on_ipod(1, "A"), on_ipod(2, "B", "Michael Jackson, Paul McCartney"),
            on_ipod(3, "C", "Zoé", "", 0)])
        self.assertEqual([(g["album"], g["pids"]) for g in groups],
                         [("Thriller", [1, 2]), ("", [3])])

    def test_estimate(self):
        self.assertEqual(collection.seconds("1:02:03"), 3723)
        self.assertEqual(collection.estimate_bytes([result("A", duration="1:00")]), 1_390_000)


if __name__ == "__main__":
    unittest.main()
