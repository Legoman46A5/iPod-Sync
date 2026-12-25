"""Onglet YouTube Music : navigation dans le catalogue, écoute, file d'attente."""
import concurrent.futures
import pathlib
import subprocess
import tempfile

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
    QMessageBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import collection, downloads, youtube
from .i18n import tr

KIND_LABELS = ((tr("Morceaux"), "songs"), (tr("Albums"), "albums"), (tr("Artistes"), "artists"),
               (tr("Playlists"), "playlists"))
TYPE_NAMES = {"album": tr("Album"), "artist": tr("Artiste"), "playlist": tr("Playlist")}


class Background(QObject):
    """Exécute les requêtes réseau hors du fil de l'interface."""
    finished = Signal(object, object, str)

    def __init__(self):
        super().__init__()
        self.pool = concurrent.futures.ThreadPoolExecutor(4)
        self.finished.connect(lambda then, result, error: then(result, error))

    def run(self, job, then):
        def task():
            try:
                self.finished.emit(then, job(), "")
            except Exception as e:
                self.finished.emit(then, None, str(e) or type(e).__name__)
        self.pool.submit(task)


def make_table(headers, fixed):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setIconSize(QSize(44, 44))
    table.verticalHeader().hide()
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.Stretch)
    for column, width in fixed.items():
        header.setSectionResizeMode(column, QHeaderView.Fixed)
        table.setColumnWidth(column, width)
    return table


class YouTubePage(QWidget):
    def __init__(self, log):
        super().__init__()
        self.log, self.background = log, Background()
        self.queue = downloads.Queue(youtube.download)
        self.items, self.history, self.generation = [], [], 0
        self.player, self.preview_dir = None, tempfile.TemporaryDirectory()
        self.on_ipod, self.free = [], None  # morceaux de l'iPod, octets libres

        self.kind = QComboBox()
        for label, value in KIND_LABELS:
            self.kind.addItem(label, value)
        self.kind.activated.connect(lambda _: self.search())
        self.query = QLineEdit(placeholderText=tr("Titre, album ou artiste, puis Entrée (Internet requis)"))
        self.query.returnPressed.connect(self.search)
        find = QPushButton(tr("Chercher"))
        find.clicked.connect(self.search)

        self.back = QPushButton(tr("← Retour"), enabled=False)
        self.back.clicked.connect(self.go_back)
        self.title = QLabel()

        self.results = make_table(["", tr("Titre"), tr("Artiste"), tr("Album / type"), tr("Durée"), "iPod"],
                                  {0: 56, 4: 70, 5: 60})
        self.results.verticalHeader().setDefaultSectionSize(50)
        self.results.itemDoubleClicked.connect(lambda item: self.activate(item.row()))

        self.listen = QPushButton(tr("▶ Écouter"))
        self.listen.clicked.connect(self.toggle_preview)
        open_button = QPushButton(tr("Ouvrir"))
        open_button.clicked.connect(lambda: self.open_selected())
        send = QPushButton(tr("Envoyer vers l'iPod"))
        send.clicked.connect(self.send_selected)
        send_all = QPushButton(tr("Tout envoyer"))
        send_all.clicked.connect(lambda: self.enqueue(self.items))

        self.waiting = make_table([tr("Morceau"), tr("État"), tr("Avancement")], {1: 170, 2: 100})
        self.waiting.setMaximumHeight(150)
        cancel = QPushButton(tr("Annuler"))
        cancel.clicked.connect(lambda: self.on_queue(self.queue.cancel))
        retry = QPushButton(tr("Réessayer"))
        retry.clicked.connect(lambda: self.on_queue(self.queue.retry))
        clear = QPushButton(tr("Effacer les terminés"))
        clear.clicked.connect(self.queue.clear_finished)

        layout = QVBoxLayout(self)
        for widgets in ((self.kind, self.query, find), (self.back, self.title)):
            row = QHBoxLayout()
            for w in widgets:
                row.addWidget(w, 1 if w in (self.query, self.title) else 0)
            layout.addLayout(row)
        layout.addWidget(self.results)
        row = QHBoxLayout()
        for w in (self.listen, open_button, send, send_all):
            row.addWidget(w)
        layout.addLayout(row)
        self.queue_panel = QWidget()
        panel = QVBoxLayout(self.queue_panel)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.addWidget(QLabel(tr("File d'attente")))
        panel.addWidget(self.waiting)
        row = QHBoxLayout()
        for w in (cancel, retry, clear):
            row.addWidget(w)
        row.addStretch()
        panel.addLayout(row)
        layout.addWidget(self.queue_panel)
        self.queue_panel.hide()

    # --- catalogue --------------------------------------------------------
    def load(self, title, job, remember):
        self.generation += 1
        generation, previous = self.generation, (self.title.text(), self.items)
        self.title.setText(tr("Chargement…"))

        def then(items, error):
            if generation != self.generation:
                return  # une demande plus récente a remplacé celle-ci
            if error:
                self.title.setText(previous[0])
                self.log(f"YouTube Music : {error}")
                return
            if remember and previous[1]:
                self.history.append(previous)
            self.show_items(title, items)

        self.background.run(job, then)

    def search(self):
        query, kind = self.query.text().strip(), self.kind.currentData()
        if query:
            self.history.clear()
            self.load(f"{self.kind.currentText()} : {query}",
                      lambda: youtube.search(query, kind=kind), remember=False)

    def go_back(self):
        if self.history:
            self.generation += 1
            self.show_items(*self.history.pop())

    def show_items(self, title, items):
        self.title.setText(f"{title} — {len(items)}")
        self.items = items
        self.back.setEnabled(bool(self.history))
        self.results.setRowCount(len(items))
        for row, item in enumerate(items):
            note = item["album"]
            if item["type"] != "song":
                note = " · ".join(x for x in (TYPE_NAMES[item["type"]], note) if x)
            values = ["", item["titre"], item["artiste"], note, item["duree"],
                      collection.mark(item, self.on_ipod)]
            for column, value in enumerate(values):
                self.results.setItem(row, column, QTableWidgetItem(value))
        generation = self.generation
        for row, item in enumerate(items):
            url = youtube.cover_url(item["vignettes"], 88)
            if url:
                self.background.run(lambda u=url: youtube.fetch(u),
                                    lambda data, error, r=row, g=generation: self.set_cover(g, r, data))

    def set_library(self, tracks, free):
        self.on_ipod, self.free = tracks, free
        for row, item in enumerate(self.items):
            self.results.item(row, 5).setText(collection.mark(item, tracks))

    def set_cover(self, generation, row, data):
        pixmap = QPixmap()
        if generation == self.generation and data and pixmap.loadFromData(data):
            self.results.item(row, 0).setIcon(QIcon(pixmap))

    def selected(self):
        return [self.items[r] for r in sorted({i.row() for i in self.results.selectedIndexes()})]

    def activate(self, row):
        if self.items[row]["type"] == "song":
            self.enqueue([self.items[row]])
        else:
            self.open_item(self.items[row])

    def open_item(self, item):
        self.load(item["titre"], lambda: youtube.open_item(item), remember=True)

    def open_selected(self):
        chosen = self.selected()
        if len(chosen) == 1 and chosen[0]["type"] != "song":
            self.open_item(chosen[0])

    # --- envoi ------------------------------------------------------------
    def send_selected(self):
        self.enqueue(self.selected())

    def enqueue(self, items):
        items = list(items)
        if not items:
            return

        def then(songs, error):
            if error:
                self.log(f"YouTube Music : {error}")
            elif songs:
                self.add_to_queue(songs)
            else:
                self.log(tr("Ouvrez l'artiste pour choisir ses albums ou morceaux."))

        self.background.run(lambda: youtube.songs_of(items), then)

    def add_to_queue(self, songs):
        new = [s for s in songs if not collection.matches(s, self.on_ipod, same_album=True)]
        if len(new) < len(songs):
            self.log(tr("{number} morceau(x) déjà sur l'iPod, non retéléchargé(s)").format(number=len(songs) - len(new)))
        if not new:
            return
        if self.free is not None:
            waiting = [j.song for j in self.queue.jobs if j.state in downloads.ACTIVE]
            need = collection.estimate_bytes(waiting + new)
            available = max(self.free - collection.RESERVE, 0)
            if need > available:
                QMessageBox.warning(
                    self, "iPod Sync", tr(
                        "Pas assez de place sur l'iPod.\n\n"
                        "À envoyer (file d'attente comprise) : environ {need} Mo\n"
                        "Disponible : {available} Mo"
                    ).format(need=f"{need / 1e6:.0f}", available=f"{available / 1e6:.0f}"))
                return
        self.log(tr("{number} morceau(x) ajouté(s) à la file d'attente").format(number=self.queue.add(new)))

    def on_queue(self, action):
        for row in sorted({i.row() for i in self.waiting.selectedIndexes()}):
            if row < len(self.queue.jobs):
                action(self.queue.jobs[row])
        self.refresh_queue()

    def refresh_queue(self):
        jobs = self.queue.jobs
        self.queue_panel.setVisible(bool(jobs))
        self.waiting.setRowCount(len(jobs))
        for row, job in enumerate(jobs):
            values = [f"{job.song['artiste']} — {job.song['titre']}", tr(job.state),
                      f"{job.percent} %" if job.state == downloads.LOADING else ""]
            for column, value in enumerate(values):
                cell = self.waiting.item(row, column)
                if cell is None:
                    cell = QTableWidgetItem()
                    self.waiting.setItem(row, column, cell)
                cell.setText(value)
                cell.setToolTip(job.error)

    # --- écoute -----------------------------------------------------------
    def toggle_preview(self):
        if self.player and self.player.poll() is None:
            return self.stop_preview()
        chosen = [i for i in self.selected() if i["type"] == "song"]
        if not chosen:
            self.log(tr("Sélectionnez un morceau à écouter."))
            return
        self.listen.setEnabled(False)
        self.listen.setText(tr("Chargement…"))
        song, folder = chosen[0], pathlib.Path(self.preview_dir.name)

        def then(path, error):
            self.listen.setEnabled(True)
            if error:
                self.listen.setText(tr("▶ Écouter"))
                self.log(tr("Écoute impossible : {error}").format(error=error))
                return
            self.player = subprocess.Popen(["/usr/bin/afplay", str(path)])
            self.listen.setText(tr("■ Arrêter"))

        self.background.run(lambda: youtube.download(song, folder, log=lambda *_: None), then)

    def stop_preview(self):
        if self.player:
            self.player.terminate()
            self.player = None
        self.listen.setText(tr("▶ Écouter"))

    def shutdown(self):
        self.stop_preview()
        self.queue.shutdown()
        self.background.pool.shutdown(wait=False, cancel_futures=True)
        self.preview_dir.cleanup()
