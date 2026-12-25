import sys
import tempfile

if "--verifier-youtube" in sys.argv:  # contrôle de l'application construite, sans iPod
    from ipodsync import media, youtube

    with tempfile.TemporaryDirectory() as tmp:
        song = youtube.search("Kevin MacLeod Monkeys Spinning Monkeys", limit=1)[0]
        track = media.probe(youtube.download(song, tmp))
        print("OK", track.title, track.extension, track.has_cover)
    raise SystemExit(0)

if "--verifier-autonome" in sys.argv:  # outils embarqués et lecture de l'iPod, sans rien écrire
    import pathlib
    import subprocess

    from ipodsync import artwork, device, media, sync, youtube

    for name in ("ffmpeg", "ffprobe", "qjs"):
        path = media.tool(name)
        subprocess.run([path, "-e", "1"] if name == "qjs" else [path, "-version"], check=True,
                       capture_output=True)
        print(name, "embarqué" if path.startswith(sys._MEIPASS) else f"EXTERNE : {path}")
    with tempfile.TemporaryDirectory() as tmp:
        wav = pathlib.Path(tmp) / "essai.wav"
        picture = pathlib.Path(tmp) / "essai.png"
        for source, out in (("sine=duration=1", wav), ("color=red:size=300x300:duration=1", picture)):
            subprocess.run([media.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", source,
                            "-frames:v" if out is picture else "-t", "1", str(out)], check=True)
        print("conversion", media.prepare(wav, tmp).extension, "pochette", len(artwork.render(picture)))
    if device.list_udids():
        with device.Device() as dev:
            print("iPod lu :", len(sync.snapshot(dev)["morceaux"]), "morceaux")
    else:
        print("aucun iPod branché")
    raise SystemExit(0)

if "--essai-usb" in sys.argv:  # Windows : essai de notre service à la place de celui d'Apple
    from ipodsync import essai_usb

    essai_usb.main()
    raise SystemExit(0)

from ipodsync.gui import main

raise SystemExit(main())
