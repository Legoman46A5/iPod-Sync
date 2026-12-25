# Rapport de compatibilité (25 décembre 2026)

Appareil : iPod touch 2G MC086NF, iPod2,1, iOS 4.2.1 (8C148). Hôte : Mac M4, macOS 27.3.

## Confirmé par l'utilisateur sur l'iPod
| Fonction | Résultat |
|---|---|
| Ajout MP3 et AAC, lecture dans Musique | OK |
| Base modifiée avec signature cbk nulle | acceptée |
| Pochettes | affichées |
| Envoi depuis YouTube Music par l'application | OK |
| Modification d'un titre | OK |
| Listes de lecture | OK |
| Ajout d'un WAV (converti en ALAC, sans perte) | OK |
| Suppression d'un album entier depuis la vue « Albums » | OK |
| Repérage ✓ des titres déjà sur l'iPod (dans l'application) | OK |

Après la demande de test incluant le redémarrage, l'utilisateur a indiqué « tout marche » ;
les écrans Albums et Cover Flow n'ont pas été détaillés un par un.

## Exécuté par l'outil, pas confirmé explicitement
- FLAC → ALAC avec pochette intégrée (seul le WAV a été confirmé).
- Export : fichier identique à celui envoyé.

## Testé sans l'iPod seulement
Conversion WAV 96 kHz, restauration après échec d'envoi, refus d'un envoi trop gros.

## Jamais essayé
AIFF, OGG/Opus, plusieurs centaines de morceaux, débranchement réel pendant l'écriture,
commande « restaurer » sur l'appareil.

## Mesures (25 décembre 2026, 66 morceaux sur l'iPod)
- Lecture de la bibliothèque : moins d'une seconde.
- Sauvegarde avant envoi : 0,65 s.
- Téléchargement YouTube : environ 1 s pour un morceau, 20 morceaux en 20 s (essais sur le Mac).
- Fichiers issus de YouTube : AAC-LC 128 kbit/s, 44,1 kHz, stéréo, sans réencodage.

## Limites
- L'application construite est autonome (ffmpeg, ffprobe, deno et libimobiledevice embarqués),
  vérifié avec l'accès à Homebrew bloqué. Jamais essayée sur un autre Mac ; Apple Silicon seulement,
  non signée ni notarisée. Les outils Homebrew embarqués imposent macOS 27.2 ou plus récent. La ligne de commande, elle, utilise toujours Homebrew.
- WAV et AIFF sont convertis en ALAC (sans perte, 16 bits, 48 kHz maximum).
- Le tri reprend une approximation de `iPhoneSortKey` (libgpod), à vérifier avec des accents.
- YouTube peut changer à tout moment : le mode rapide a un secours plus lent (6 s d'attente par\n  morceau) ; sinon, mettre à jour yt-dlp et reconstruire l'application.\n- Chaque modification copie bases et pochettes dans `sauvegardes/` ; seules les 20 plus récentes sont conservées.
