# Formats observés sur l'appareil (iPod2,1, iOS 4.2.1 8C148)

« Observé » = lu sur l'iPod. « libgpod » = repris du code source, non vérifié ici.

## Accès (observé)
- usbmux + lockdown via libimobiledevice 1.4.0 ; appairage sans dialogue.
- AFC (`/var/mobile/Media`) disponible ; AFC2 absent (code -27).
- `com.apple.mobile.iTunes` : DBVersion 4, SQLiteDB vrai.
- Domaine `com.apple.mobile.iTunes.SQLMusicLibraryPostProcessCommands` : 175 requêtes SQL
  (`SQLCommands`) et leur ordre (`UserVersionCommandSets` « 8 »).

## Fichiers (observé, bibliothèque vierge)
`/iTunes_Control/iTunes/iTunes Library.itlp/` : Library, Locations, Dynamic, Extras .itdb (SQLite)
et Locations.itdb.cbk. Ni iTunesCDB, ni Genius.itdb, ni Music/, Device/, Artwork/, HashInfo.
`DBTemp/` contient ddd.itdbm (listes On-The-Go / Genius) et une copie des bases.

## Locations.itdb.cbk (observé)
| Offset | Taille | Contenu |
|---|---|---|
| 0 | 46 | signature ; **entièrement nulle** sur la base créée par l'iPod |
| 46 | 20 | SHA-1 de la concaténation des empreintes de blocs |
| 66 | 20 × n | SHA-1 de chaque bloc de 1024 octets de Locations.itdb |

La signature hash72 (libgpod) serait `01 00`, 12 octets aléatoires, 32 octets AES-CBC ; elle
exige un IV propre à l'appareil, extrait d'une base signée par iTunes.
**Confirmé (2026-12-24) : un morceau ajouté avec signature nulle apparaît et se lit dans Musique.**

## Conventions
- Dates : secondes depuis le 2001-01-01.
- Identifiants (`pid`) : entiers 64 bits.
- `location.location` : `Fxx/NOM.ext`, relatif à `base_location.path` = `iTunes_Control/Music` (libgpod).
- `item_to_container.physical_order` : rang << 32 (requête UpdateItemToContainerForEditing).
- `avformat_info.audio_format` : 301 MP3, 502 AAC (libgpod).
- `iPhoneSortKey` / `iPhoneSortSection` n'existent que sur l'appareil ; portage libgpod approché.

## Pochettes (tailles annoncées par l'appareil ; écriture pas encore validée à l'écran)
Format de pixels `L555` (RGB555 little-endian), lignes alignées sur 16 octets, offsets sur 4096.
| FormatId | Taille |
|---|---|
| 3001 | 256×256 (marges 1 px) |
| 3002 | 128×128 (marges 1 px) |
| 3005 | 320×320 |
| 3006 | 55×55 |
| 3007 | 88×88 |

libgpod indique 56×56 pour 3006 : la valeur de l'appareil (55) fait foi.

## Protocole d'écriture
syncWillStart → verrou `/com.apple.itunes.lock_sync` → syncDidStart → écriture `.new`,
relecture, renommage → syncDidFinish.

## ArtworkDB (structure libgpod)
`/iTunes_Control/Artwork/ArtworkDB`, little-endian : mhfd(0x84) > mhsd(0x60) 1 : mhli(0x5C) >
mhii(0x98) > mhod(0x18, type 2) > mhni(0x4C) > mhod type 3 (nom `:F<fmt>_<id>.ithmb`, UTF-16LE) ;
mhsd 2 : mhla vide ; mhsd 3 : mhlf > mhif(0x7C).
Liaison : `item.artwork_cache_id` = `mhii.image_id`, `mhii.song_id` = `item.pid`,
`item.artwork_status` 1/2, `album.artwork_item_pid`.
3001 et 3002 sont en ordre récursif (Morton : haut-gauche, bas-gauche, haut-droite, bas-droite).
Les marges d'un pixel annoncées pour ces deux formats ne sont pas appliquées (comme libgpod).
