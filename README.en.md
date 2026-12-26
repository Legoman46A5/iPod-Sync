<div align="center">

[Français](README.md) · **English**

<img src="assets/icone.png" width="140" alt="iPod Sync icon">

# iPod Sync

**Bring an old iPod touch back to life, from macOS or Windows, without going through iTunes.** 🎵

![macOS](https://img.shields.io/badge/macOS-Apple%20Silicon-000000?logo=apple&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Interface](https://img.shields.io/badge/interface-PySide6-41CD52?logo=qt&logoColor=white)
![iPod](https://img.shields.io/badge/iPod%20touch%202G-iOS%204.2.1-8E8E93)

<img src="docs/preview.png" width="760" alt="The iPod Sync window showing the iPod library">

</div>

## ✨ Features

- 🎧 **Add** music by drag and drop, with automatic conversion when needed
- 🔎 **Search YouTube Music**, listen, then send to the iPod
- 🖼️ **Artwork**, song editing and **playlists**
- 💿 **Album view**, free space and duplicate detection
- 💾 **Library backup** and song export to the computer

> Built for and tried on an iPod touch 2G (MC086NF, iOS 4.2.1). Adding, playback and artwork are
> confirmed on the device: see the [compatibility report](docs/COMPATIBILITE.md) (in French).

## 🪟 Windows app
iPod Sync is also available for Windows 10 and 11 (64-bit).
Built and checked automatically, and tried with an iPod.

1. Install “Apple Devices” (Microsoft Store) or iTunes, for the USB driver.
   Without iTunes (iPod touch 2G only; from version 0.3.0): plug in the iPod and tick “Use iPod Sync without iTunes” in the installer; Apple’s USB driver is still required.
2. Download `iPod-Sync-Windows-Setup.exe` from the [latest release](https://github.com/Legoman46A5/iPod-Sync/releases/latest).
3. Run it and follow the installer (no administrator password needed).

## 🗺️ Roadmap

**Done**
- [x] Add, delete, edit and export songs
- [x] Artwork and playlists
- [x] Send from YouTube Music
- [x] Album view, free space and duplicate detection
- [x] App in French and English
- [x] Installers for Mac (`.dmg`) and Windows (`.exe`)
- [x] Windows version, tried with an iPod

**Ideas for later** (no date planned)
- [ ] Recreate a YouTube Music playlist on the iPod, with its name and order
- [ ] Sort the list by clicking the columns
- [ ] Change the artwork or genre of a whole album from the album view
- [ ] Try a library of several hundred songs

## 📦 Download
Mac and Windows installers: [latest release](https://github.com/Legoman46A5/iPod-Sync/releases/latest).

## 🚀 Build the Mac app from source
    sh scripts/installer.sh
    sh scripts/construire_app.sh     # builds dist/iPod Sync.app (standalone, no Homebrew needed to run)
    sh scripts/construire_dmg.sh     # builds dist/iPod Sync.dmg, the installer
    .venv/bin/python -m ipodsync.gui # or run the interface without building

The app keeps its backups in `~/Library/Application Support/iPodSync/` on Mac and
`%LOCALAPPDATA%\iPodSync\` on Windows, the command line in `./sauvegardes/`. The 20 most recent in each folder are kept; older ones are deleted automatically.

## ⌨️ Command line
The commands and their output are in French.

    python3 -m ipodsync info | lister          # device info | list songs
    python3 -m ipodsync sauvegarder            # back up
    python3 -m ipodsync ajouter file.mp3       # add
    python3 -m ipodsync supprimer ID           # delete
    python3 -m ipodsync exporter FOLDER ID…    # export
    python3 -m ipodsync restaurer sauvegardes/DATE   # restore

## 🌍 Languages
The app is in French when the computer is set to French, and in English otherwise.

## 🔎 YouTube Music
It uses the Internet (no account needed). At startup the app also asks GitHub whether a newer version exists and offers to download it. Downloading from YouTube is against its
terms of service: only copy what you have the right to copy.

## ⚖️ License
[GPL-3.0](LICENSE).
