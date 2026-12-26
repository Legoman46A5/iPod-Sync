"""Traductions : l'application suit la langue de l'ordinateur (français, sinon anglais)."""
import ctypes
import os
import subprocess
import sys


def _language():
    forced = os.environ.get("IPODSYNC_LANG")  # pour essayer l'autre langue
    if not forced and sys.platform == "win32":
        # L'octet de poids faible désigne la langue ; 0x0C est le français.
        french = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFF == 0x0C
        forced = "fr" if french else "en"
    if not forced:
        try:
            listing = subprocess.run(["defaults", "read", "-g", "AppleLanguages"],
                                     capture_output=True, text=True, timeout=5).stdout
            forced = listing.strip("() \n").split(",")[0].strip().strip('"')
        except (OSError, subprocess.SubprocessError):
            forced = ""
    return "fr" if forced.lower().startswith("fr") else "en"


LANG = _language()

# texte français (la clé) -> anglais
EN = {
    "Date de sortie (JJ/MM/AAAA)":
        "Release date (DD/MM/YYYY)",
    "La date s'écrit JJ/MM/AAAA.":
        "Write the date as DD/MM/YYYY.",
    "Version {version} disponible — Télécharger":
        "Version {version} available — Download",
    "Sélectionnez un morceau à écouter.":
        "Select a song to listen to.",
    "Écoute impossible : {error}":
        "Cannot play: {error}",
    "■ Arrêter":
        "■ Stop",
    "ArtworkDB : {tag} attendu à l'offset {offset}":
        "ArtworkDB: expected {tag} at offset {offset}",
    "Titre":
        "Title",
    "Artiste":
        "Artist",
    "Album":
        "Album",
    "Artiste de l'album":
        "Album artist",
    "Genre":
        "Genre",
    "Année":
        "Year",
    "N° de piste":
        "Track number",
    "Recherche de l'iPod…":
        "Looking for the iPod…",
    "Rechercher un titre, un artiste, un album":
        "Search by title, artist or album",
    "Morceaux":
        "Songs",
    "Albums":
        "Albums",
    "Durée":
        "Length",
    "Tout cocher":
        "Check all",
    "Tout décocher":
        "Uncheck all",
    "Ajouter de la musique…":
        "Add music…",
    "Supprimer":
        "Delete",
    "Modifier…":
        "Edit…",
    "Pochette…":
        "Artwork…",
    "Exporter…":
        "Export…",
    "Listes de lecture ▾":
        "Playlists ▾",
    "Actualiser":
        "Refresh",
    "Glissez vos fichiers audio n'importe où dans cette fenêtre":
        "Drag your audio files anywhere onto this window",
    "Mon iPod":
        "My iPod",
    "Journal de diagnostic":
        "Diagnostic log",
    "● Aucun iPod connecté — branchez-le en USB":
        "● No iPod connected — plug it in over USB",
    "● {name} connecté — iOS {version}":
        "● {name} connected — iOS {version}",
    "{free} Go libres sur {total} Go (encore environ {songs} morceaux)":
        "{free} GB free of {total} GB (room for about {songs} more songs)",
    "place libre inconnue":
        "free space unknown",
    "{number} morceau(x) sur l'iPod — {space}":
        "{number} song(s) on the iPod — {space}",
    "Lecture de la bibliothèque…":
        "Reading the library…",
    "Sans album":
        "No album",
    "Supprimer ({number})":
        "Delete ({number})",
    "{number} coché(s)":
        "{number} checked",
    "Envoi de {number} morceau(x) vers l'iPod…":
        "Sending {number} song(s) to the iPod…",
    "Ajout de {number} fichier(s)…":
        "Adding {number} file(s)…",
    "Ajouter de la musique":
        "Add music",
    "\n… et {number} autre(s)":
        "\n… and {number} more",
    "Supprimer définitivement {number} morceau(x) de l'iPod ?\n\n{titles}\n\nLes fichiers audio ne sont pas sauvegardés : exportez-les d'abord si besoin.":
        "Permanently delete {number} song(s) from the iPod?\n\n{titles}\n\nThe audio files are not backed up: export them first if you need them.",
    "Suppression…":
        "Deleting…",
    "Choisir une pochette":
        "Choose artwork",
    "Envoi de la pochette…":
        "Sending artwork…",
    "Exporter vers":
        "Export to",
    "Export…":
        "Exporting…",
    "Modifier le morceau":
        "Edit song",
    "Laissez vide un champ à ne pas changer.":
        "Leave a field empty to keep it unchanged.",
    "L'année et la piste sont des nombres.":
        "Year and track number must be numbers.",
    "Modification…":
        "Saving changes…",
    "Mise à jour de la liste « {name} »…":
        "Updating playlist “{name}”…",
    "Nouvelle liste":
        "New playlist",
    "Nom de la liste :":
        "Playlist name:",
    "Nouvelle liste avec la sélection…":
        "New playlist from selection…",
    "Ajouter la sélection":
        "Add selection",
    "Retirer la sélection":
        "Remove selection",
    "Supprimer la liste":
        "Delete playlist",
    "Attendez la fin de l'opération en cours.":
        "Wait for the current operation to finish.",
    "{number} morceau(x) pas encore envoyé(s). Quitter quand même ?":
        "{number} song(s) not sent yet. Quit anyway?",
    "Images (*.jpg *.jpeg *.png)":
        "Images (*.jpg *.jpeg *.png)",
    "Artistes":
        "Artists",
    "Playlists":
        "Playlists",
    "Playlist":
        "Playlist",
    "Album / type":
        "Album / type",
    "Morceau":
        "Song",
    "État":
        "Status",
    "Avancement":
        "Progress",
    "En attente":
        "Waiting",
    "Téléchargement":
        "Downloading",
    "Prêt":
        "Ready",
    "Envoi vers l'iPod":
        "Sending to iPod",
    "Terminé":
        "Done",
    "Échec":
        "Failed",
    "Annulé":
        "Cancelled",
    "Titre, album ou artiste, puis Entrée (Internet requis)":
        "Song, album or artist, then Enter (Internet required)",
    "Chercher":
        "Search",
    "← Retour":
        "← Back",
    "▶ Écouter":
        "▶ Listen",
    "Ouvrir":
        "Open",
    "Envoyer vers l'iPod":
        "Send to iPod",
    "Tout envoyer":
        "Send all",
    "Annuler":
        "Cancel",
    "Réessayer":
        "Retry",
    "Effacer les terminés":
        "Clear finished",
    "File d'attente":
        "Queue",
    "Chargement…":
        "Loading…",
    "Ouvrez l'artiste pour choisir ses albums ou morceaux.":
        "Open the artist to choose albums or songs.",
    "{number} morceau(x) déjà sur l'iPod, non retéléchargé(s)":
        "{number} song(s) already on the iPod, not downloaded again",
    "Pas assez de place sur l'iPod.\n\nÀ envoyer (file d'attente comprise) : environ {need} Mo\nDisponible : {available} Mo":
        "Not enough space on the iPod.\n\nTo send (including the queue): about {need} MB\nAvailable: {available} MB",
    "{number} morceau(x) ajouté(s) à la file d'attente":
        "{number} song(s) added to the queue",
    "relecture différente après écriture : {path}":
        "read-back mismatch after writing: {path}",
    "Échec : restauration des bases d'origine…":
        "Failed: restoring the original databases…",
    "l'iPod n'a pas renvoyé ses commandes SQL":
        "the iPod did not return its SQL commands",
    "{file} présent : fermez Musique et redémarrez l'iPod":
        "{file} is present: close Music and restart the iPod",
    "Sauvegarde : {path}":
        "Backup: {path}",
    "Envoi de {name}…":
        "Sending {name}…",
    "taille incorrecte sur l'iPod : {path}":
        "wrong size on the iPod: {path}",
    "Analyse de {name}…":
        "Analyzing {name}…",
    "espace insuffisant sur l'iPod : {need} Mo à envoyer, {free} Mo libres":
        "not enough space on the iPod: {need} MB to send, {free} MB free",
    "Déjà présent, ignoré : {title}":
        "Already there, skipped: {title}",
    "Exporté : {name}":
        "Exported: {name}",
    "Sauvegarde restaurée.":
        "Backup restored.",
    "erreur AFC {code} : {what}":
        "AFC error {code}: {what}",
    "bibliothèque {name} introuvable (brew install libimobiledevice)":
        "library {name} not found (brew install libimobiledevice)",
    "aucun appareil iOS détecté en USB":
        "no iOS device detected over USB",
    "échec de la connexion lockdown/appairage (code {code})":
        "lockdown/pairing connection failed (code {code})",
    "service {name} indisponible (code {code})":
        "service {name} unavailable (code {code})",
    "notification_proxy indisponible (code {code})":
        "notification_proxy unavailable (code {code})",
    "notification {name} non envoyée":
        "notification {name} not sent",
    "l'iPod reste occupé : débloquez-le, fermez Musique puis réessayez":
        "the iPod is still busy: unlock it, close Music and try again",
    "écriture bloquée : {path}":
        "write stalled: {path}",
    "{name} introuvable (brew install ffmpeg)":
        "{name} not found (brew install ffmpeg)",
    "{name} : fichier illisible":
        "{name}: unreadable file",
    "{name} : aucune piste audio":
        "{name}: no audio track",
    "{name} : conversion impossible":
        "{name}: conversion failed",
    "{name} : format non lisible tel quel par l'iPod":
        "{name}: format the iPod cannot play as is",
    "YouTube : lancez « sh scripts/installer.sh » puis utilisez .venv/bin/python ou l'application":
        "YouTube: run “sh scripts/installer.sh”, then use .venv/bin/python or the app",
    "préparation impossible : {title}":
        "could not prepare: {title}",
    "yt-dlp absent : lancez « sh scripts/installer.sh »":
        "yt-dlp is missing: run “sh scripts/installer.sh”",
    "identifiant YouTube invalide":
        "invalid YouTube identifier",
    "Téléchargement : {artist} — {title}":
        "Downloading: {artist} — {title}",
    "téléchargement impossible : {error}":
        "download failed: {error}",
    "Pochette non récupérée : {error}":
        "Could not get artwork: {error}",
    "Locations.itdb.cbk porte une signature hash72 : écriture non gérée":
        "Locations.itdb.cbk has a hash72 signature: writing is not supported",
    "impossible de trouver un nom de fichier libre":
        "could not find a free file name",
    "aucun morceau avec l'identifiant {pid}":
        "no song with identifier {pid}",
    "la liste contient un identifiant inconnu":
        "the playlist contains an unknown identifier",
    "aucune liste nommée {name}":
        "no playlist named {name}",
    "l'iPod n'a pas fourni les commandes de tri attendues":
        "the iPod did not provide the expected sorting commands",
    "base {schema} corrompue après modification":
        "database {schema} corrupted after the change",
    "{number} morceau(x) sans emplacement":
        "{number} song(s) without a file location",
    "chemin suspect sur l'appareil : {path}":
        "suspicious path on the device: {path}",
    "copie incomplète de {path} : {size} / {total}":
        "incomplete copy of {path}: {size} / {total}",
    "image illisible : {path}":
        "unreadable image: {path}",
}


def tr(text):
    return text if LANG == "fr" else EN.get(text, text)
