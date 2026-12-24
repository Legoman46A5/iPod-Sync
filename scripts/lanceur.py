import sys
import tempfile

if "--verifier-youtube" in sys.argv:  # contrôle de l'application construite, sans iPod
    from ipodsync import media, youtube

    with tempfile.TemporaryDirectory() as tmp:
        song = youtube.search("Kevin MacLeod Monkeys Spinning Monkeys", limit=1)[0]
        track = media.probe(youtube.download(song, tmp))
        print("OK", track.title, track.extension, track.has_cover)
    raise SystemExit(0)

from ipodsync.gui import main

raise SystemExit(main())
