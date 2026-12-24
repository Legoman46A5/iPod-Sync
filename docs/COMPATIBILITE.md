# Rapport de compatibilité (24 décembre 2026)

Appareil : iPod touch 2G MC086NF, iPod2,1, iOS 4.2.1 (8C148). Hôte : Mac M4, macOS 27.3.

## Validé sur l'iPod, constaté à l'écran
| Fonction | Résultat |
|---|---|
| Ajout MP3 et AAC, lecture dans Musique | OK |
| Base modifiée avec signature cbk nulle | acceptée |
| Pochette (mire 4 couleurs, image externe) | affichée |

L'utilisateur a indiqué « tout marche » après la demande de test incluant le redémarrage ;
les écrans Albums et Cover Flow n'ont pas été détaillés un par un.

## Exécuté et relu par l'outil, pas encore vérifié à l'écran
FLAC → ALAC avec pochette intégrée, modification des métadonnées, liste de lecture,
suppression (fichier effacé), export (identique au fichier envoyé).

YouTube Music : envoi d'un morceau sous licence libre par la ligne de commande (avec pochette) ;
recherche et téléchargement vérifiés dans l'application construite. À vérifier à l'écran.

## Testé sans l'iPod seulement
Conversion WAV 96 kHz, restauration après échec d'envoi.

## Jamais essayé
AIFF, OGG/Opus, gros volumes (centaines de morceaux), débranchement réel pendant l'écriture,
commande « restaurer » sur l'appareil, ajout par l'interface graphique (la lecture l'est).

## Limites
- L'application dépend de libimobiledevice et ffmpeg installés par Homebrew sur ce Mac.
- WAV et AIFF sont convertis en ALAC (sans perte, 16 bits, 48 kHz maximum).
- Le tri reprend une approximation de `iPhoneSortKey` (libgpod), à vérifier avec des accents.
- Chaque modification copie bases et pochettes dans `sauvegardes/` ; seules les 20 plus récentes sont conservées.
