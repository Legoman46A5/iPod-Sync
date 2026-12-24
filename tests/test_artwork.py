import pathlib
import struct
import subprocess
import tempfile
import unittest

from ipodsync import artwork, media, youtube


class ArtworkTests(unittest.TestCase):
    def test_db_round_trip(self):
        images = [{"id": 100 + n, "song_id": -5 - n, "source_size": 123,
                   "formats": {f: artwork.packed_size(f) for f in artwork.FORMATS}}
                  for n in range(2)]
        data = artwork.build_db(images)
        self.assertEqual(struct.unpack_from("<I", data, 8)[0], len(data))
        self.assertEqual(artwork.parse_db(data), images)

    def test_pixel_order_and_colour(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "r.png"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64",
                            "-frames:v", "1", str(src)], check=True)
            out = artwork.render(src)
        self.assertEqual({f: len(d) for f, d in out.items()},
                         {f: artwork.packed_size(f) for f in artwork.FORMATS})
        self.assertEqual(struct.unpack_from("<H", out[3005])[0], 0x8000 | 31 << 10)
        self.assertEqual(len(out[3006]), 56 * 55 * 2)

    def test_youtube_tagging_keeps_audio_and_adds_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            for args in (["-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac", str(d / "a.m4a")],
                         ["-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", str(d / "c.jpg")]):
                subprocess.run(["ffmpeg", "-v", "error", *args], check=True)
            youtube.tag(d / "a.m4a", d / "c.jpg", {"title": "T", "artist": "A", "track": "3/9"},
                        d / "o.m4a")
            t = media.probe(d / "o.m4a")
        self.assertEqual((t.title, t.artist, t.track_number, t.has_cover), ("T", "A", 3, True))
        self.assertEqual(youtube.cover_url([{"url": "x=w60-h60-l90", "width": 60}], 600),
                         "x=w600-h600-l90")

    def test_video_clips_are_replaced_or_dropped(self):
        def entry(video_id, title, kind, seconds=200, artist="A"):
            return {"videoId": video_id, "title": title, "videoType": kind,
                    "duration_seconds": seconds, "artists": [{"name": artist}]}

        class Catalog:
            def search(self, query, **_):
                return [entry("autre", "Chanson", youtube.AUDIO_TRACK, artist="B"),
                        entry("audio", "Chanson", youtube.AUDIO_TRACK)]

        clip = entry("clip", "Chanson (Official Video)", "MUSIC_VIDEO_TYPE_OMV", 230)
        self.assertEqual(youtube._audio_version(Catalog(), clip)["videoId"], "audio")
        unknown = entry("vlog", "Autre chose", "MUSIC_VIDEO_TYPE_UGC")
        self.assertIsNone(youtube._audio_version(Catalog(), unknown))

    def test_morton(self):
        self.assertEqual([artwork._morton(x, y) for x, y in ((0, 0), (0, 1), (1, 0), (1, 1), (2, 0))],
                         [0, 1, 2, 3, 8])


if __name__ == "__main__":
    unittest.main()
