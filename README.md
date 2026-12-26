<div align="center">

**Français** · [English](README.en.md)

<img src="assets/icone.png" width="140" alt="Icône d'iPod Sync">

# iPod Sync

**Redonne vie à un vieil iPod touch, depuis macOS ou Windows, sans passer par iTunes.** 🎵

![macOS](https://img.shields.io/badge/macOS-Apple%20Silicon-000000?logo=apple&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Interface](https://img.shields.io/badge/interface-PySide6-41CD52?logo=qt&logoColor=white)
![iPod](https://img.shields.io/badge/iPod%20touch%202G-iOS%204.2.1-8E8E93)

<img src="docs/apercu.png" width="760" alt="La fenêtre d'iPod Sync avec la bibliothèque de l'iPod">

</div>

## ✨ Ce qu'il sait faire

- 🎧 **Ajouter** de la musique par glisser-déposer, avec conversion automatique si besoin
- 🔎 **Chercher sur YouTube Music**, écouter, puis envoyer vers l'iPod
- 🖼️ **Pochettes**, modification des titres et **listes de lecture**
- 💿 **Vue par albums**, place restante et repérage des doublons
- 💾 **Sauvegarde** de la bibliothèque et export des morceaux vers l'ordinateur

> Conçu et essayé sur un iPod touch 2G (MC086NF, iOS 4.2.1). Ajout, lecture et pochettes sont
> validés sur l'appareil : voir le [rapport de compatibilité](docs/COMPATIBILITE.md).

## 🪟 Application Windows
iPod Sync existe aussi pour Windows 10 et 11 (64 bits).
Version construite et contrôlée automatiquement, et essayée avec un iPod.

1. Installer « Appareils Apple » (Microsoft Store) ou iTunes, pour le pilote USB.
   Sans iTunes (iPod touch 2G seulement ; à partir de la version 0.3.0) : branchez l’iPod puis cochez « Utiliser iPod Sync sans iTunes » dans l’installateur ; le pilote USB d’Apple reste nécessaire.
2. Télécharger `iPod-Sync-Windows-Setup.exe` dans la [dernière release](https://github.com/Legoman46A5/iPod-Sync/releases/latest).
3. Le lancer et suivre l'installation (sans mot de passe administrateur).

## 🗺️ Feuille de route

**Fait**
- [x] Ajout, suppression, modification et export de morceaux
- [x] Pochettes et listes de lecture
- [x] Envoi depuis YouTube Music
- [x] Vue par albums, place libre et repérage des doublons
- [x] Application en français et en anglais
- [x] Installateurs pour Mac (`.dmg`) et Windows (`.exe`)
- [x] Version Windows, essayée avec un iPod

**Idées pour la suite** (sans date prévue)
- [ ] Recréer sur l'iPod une playlist YouTube Music, avec son nom et son ordre
- [ ] Trier la liste en cliquant sur les colonnes
- [ ] Modifier la pochette ou le genre d'un album entier depuis la vue « Albums »
- [ ] Essayer une bibliothèque de plusieurs centaines de morceaux

## 📦 Téléchargement
Installateurs Mac et Windows : [dernière release](https://github.com/Legoman46A5/iPod-Sync/releases/latest).

## 🚀 Construire l'application Mac depuis les sources
    sh scripts/installer.sh
    sh scripts/construire_app.sh     # produit dist/iPod Sync.app (autonome, sans Homebrew à l’usage)
    sh scripts/construire_dmg.sh     # produit dist/iPod Sync.dmg, l'installateur
    .venv/bin/python -m ipodsync.gui # ou lancer l'interface sans construire

Les sauvegardes de l'application vont dans `~/Library/Application Support/iPodSync/` sur Mac
et `%LOCALAPPDATA%\iPodSync\` sous Windows,
celles de la ligne de commande dans `./sauvegardes/`. Les 20 plus récentes de chaque dossier sont
conservées, les plus anciennes sont effacées automatiquement.

## ⌨️ Commandes (depuis ce dossier)
    python3 -m ipodsync info | sonder | lister
    python3 -m ipodsync sauvegarder
    python3 -m ipodsync analyser DOSSIER
    python3 -m ipodsync comparer AVANT APRES
    python3 -m ipodsync ajouter fichier.mp3 fichier.m4a
    python3 -m ipodsync ajouter fichier.m4a --pochette image.jpg
    python3 -m ipodsync pochette image.jpg IDENTIFIANT…
    python3 -m ipodsync supprimer IDENTIFIANT
    python3 -m ipodsync modifier IDENTIFIANT --titre "…" --artiste "…"
    python3 -m ipodsync exporter DOSSIER IDENTIFIANT…
    python3 -m ipodsync liste "Nom" IDENTIFIANT…   (--supprimer pour l'effacer)
    python3 -m ipodsync restaurer sauvegardes/DATE

## 🌍 Langues
L'application est en français si l'ordinateur est en français, en anglais sinon. La ligne de commande
reste en français.

## 🧪 Tests
    python3 -m unittest tests.test_tools tests.test_library tests.test_artwork tests.test_downloads tests.test_collection tests.test_i18n


## 💿 Albums, place libre et doublons
Dans « Mon iPod », la vue « Albums » permet de cocher un album entier (double-clic : ses titres). La
barre du haut indique la place libre ; un envoi trop gros est refusé avant le téléchargement. Dans
les résultats YouTube, ✓ signale ce qui est déjà sur l'iPod.

## 🔎 YouTube Music
Onglet « YouTube Music » de l'application : morceaux, albums, artistes et playlists ; écoute avant
envoi ; file d'attente (6 téléchargements en parallèle, envoi par lots de 10 au plus). Ou :

    .venv/bin/python -m ipodsync chercher "artiste titre"
    .venv/bin/python -m ipodsync youtube "artiste titre"    # envoie le premier résultat

Elle utilise Internet (aucun compte). Au démarrage, l'application demande aussi à GitHub s'il existe une version plus récente et propose de la télécharger. Télécharger depuis YouTube est contraire à ses
conditions d'utilisation : ne copiez que ce que vous avez le droit de copier.
Si les téléchargements cessent de fonctionner (YouTube change souvent), mettez à jour puis
reconstruisez : `sh scripts/installer.sh && uv pip install --python .venv/bin/python -U "yt-dlp[default]" ytmusicapi && sh scripts/construire_app.sh`.

## ⚖️ Licence
[GPL-3.0](LICENSE).
