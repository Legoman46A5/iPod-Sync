"""Interface graphique (PySide6). Toute la logique reste dans le moteur (sync.py)."""
import sys
import threading
import traceback

from PySide6.QtCore import QDate, QLibraryInfo, QSize, Qt, QThread, QTimer, QTranslator, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget)

from . import __version__, collection, device, maj, sync
from .artwork import stride_pixels
from .cli import collect_info
from .gui_youtube import YouTubePage
from .i18n import LANG, tr

AUDIO = (".mp3", ".m4a", ".aac", ".wav", ".aif", ".aiff", ".flac", ".ogg", ".opus")
FIELDS = ((tr("Titre"), "title"), (tr("Artiste"), "artist"), (tr("Album"), "album"),
          (tr("Artiste de l'album"), "album_artist"), (tr("Genre"), "genre"),
          (tr("Année"), "year"), (tr("Date de sortie (JJ/MM/AAAA)"), "released"),
          (tr("N° de piste"), "track_number"))


class Worker(QThread):
    log = Signal(str)
    progress = Signal(int)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, job):
        super().__init__()
        self.job = job

    def run(self):
        try:
            with device.Device() as dev:
                self.done.emit(self.job(dev, self))
        except Exception as e:
            self.log.emit(traceback.format_exc())
            self.failed.emit(str(e))

    def report(self, done, total):
        self.progress.emit(int(done * 1000 / total) if total else 0)


def thumbnail(data):
    side = 88
    stride = stride_pixels(side) * 2
    if len(data) < stride * side:
        return QIcon()
    image = QImage(data, side, side, stride, QImage.Format_RGB555)
    return QIcon(QPixmap.fromImage(image.copy()))


class Window(QMainWindow):
    update_found = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"iPod Sync {__version__}")
        self.resize(960, 800)
        self.setAcceptDrops(True)
        self.worker, self.connected, self.data = None, False, None
        self.checked = set()  # pid cochés, conservés quand la recherche filtre la liste
        self.rows = []  # pid représentés par chaque ligne (un morceau ou un album)

        self.update_button = QPushButton()  # affiché seulement si une version plus récente existe
        self.update_button.hide()
        self.update_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(maj.PAGE)))
        self.update_found.connect(self.show_update)

        self.status = QLabel(tr("Recherche de l'iPod…"))
        self.storage = QProgressBar()
        self.storage.setTextVisible(False)  # macOS ne dessine pas le texte d'une barre
        self.summary = QLabel()
        self.summary.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.search = QLineEdit(placeholderText=tr("Rechercher un titre, un artiste, un album"))
        self.search.textChanged.connect(self.fill)
        self.view = QComboBox()
        self.view.addItems([tr("Morceaux"), tr("Albums")])
        self.view.currentIndexChanged.connect(self.change_view)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["", tr("Titre"), tr("Artiste"), tr("Album"), tr("Durée")])
        self.table.setIconSize(QSize(44, 44))
        self.table.verticalHeader().setDefaultSectionSize(50)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        for column, width in ((0, 84), (4, 70)):
            header.setSectionResizeMode(column, QHeaderView.Fixed)
            self.table.setColumnWidth(column, width)
        self.table.itemDoubleClicked.connect(lambda item: self.activate(item.row()))

        self.table.itemChanged.connect(self.check_changed)
        self.table.itemSelectionChanged.connect(self.update_delete)

        selection = QHBoxLayout()
        self.check_all = QPushButton(tr("Tout cocher"))
        self.check_all.clicked.connect(lambda: self.set_checks(True))
        uncheck = QPushButton(tr("Tout décocher"))
        uncheck.clicked.connect(lambda: self.set_checks(False))
        self.count = QLabel()
        for widget in (self.check_all, uncheck, self.count):
            selection.addWidget(widget)
        selection.addStretch()

        buttons = QHBoxLayout()
        self.buttons = []
        for text, slot in ((tr("Ajouter de la musique…"), self.choose), (tr("Supprimer"), self.delete),
                           (tr("Modifier…"), self.edit), (tr("Pochette…"), self.cover),
                           (tr("Exporter…"), self.export), (tr("Listes de lecture ▾"), self.playlists),
                           (tr("Actualiser"), self.refresh)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            buttons.addWidget(button)
            self.buttons.append(button)
        self.delete_button = self.buttons[1]

        drop = QLabel(tr("Glissez vos fichiers audio n'importe où dans cette fenêtre"))
        drop.setAlignment(Qt.AlignCenter)
        drop.setStyleSheet("border: 2px dashed palette(mid); border-radius: 8px; padding: 10px;")
        self.progress = QProgressBar(maximum=1000)
        self.progress.hide()
        self.journal = QPlainTextEdit(readOnly=True, maximumBlockCount=500)
        self.journal.setMaximumHeight(80)

        library_page = QWidget()
        page = QVBoxLayout(library_page)
        top = QHBoxLayout()
        top.addWidget(self.view)
        top.addWidget(self.search, 1)
        page.addLayout(top)
        page.addLayout(selection)
        page.addWidget(self.table)
        page.addLayout(buttons)

        self.tabs = QTabWidget()
        self.tabs.addTab(library_page, tr("Mon iPod"))
        self.youtube = YouTubePage(self.journal_line)
        self.tabs.addTab(self.youtube, "YouTube Music")

        layout = QVBoxLayout()
        for widget in (self.update_button, self.status, self.summary, self.storage, self.tabs):
            layout.addWidget(widget)
        self.tabs.currentChanged.connect(lambda tab: drop.setVisible(tab == 0))
        for widget in (drop, self.progress, QLabel(tr("Journal de diagnostic")), self.journal):
            layout.addWidget(widget)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        self.timer = QTimer(self, interval=3000)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        self.pump = QTimer(self, interval=500)
        self.pump.timeout.connect(self.send_downloads)
        self.pump.start()
        self.set_enabled(False)
        QTimer.singleShot(0, self.poll)

    def check_update(self):
        def job():
            version = maj.check()
            if version:
                self.update_found.emit(version)

        threading.Thread(target=job, daemon=True).start()

    def show_update(self, version):
        self.update_button.setText(
            tr("Version {version} disponible — Télécharger").format(version=version))
        self.update_button.show()

    # --- tâches -----------------------------------------------------------
    def busy(self):
        return self.worker is not None

    def set_enabled(self, on):
        for button in self.buttons:
            button.setEnabled(on)

    def run(self, job, message, then=None, failed=None):
        if self.busy():
            return
        self.journal.appendPlainText(message)
        self.set_enabled(False)
        self.progress.setValue(0)
        self.progress.show()
        worker = self.worker = Worker(job)
        outcome = {}
        worker.log.connect(self.journal.appendPlainText)
        worker.progress.connect(self.progress.setValue)
        worker.done.connect(lambda result: outcome.update(result=result))
        worker.failed.connect(lambda text: outcome.update(error=text))

        def finished():
            self.worker = None
            self.progress.hide()
            self.set_enabled(self.connected)
            if "error" in outcome:
                if failed:
                    failed(outcome["error"])
                QMessageBox.warning(self, "iPod Sync", outcome["error"])
            elif then:
                then(outcome.get("result"))

        worker.finished.connect(finished)
        worker.start()

    def poll(self):
        if self.busy():
            return
        connected = bool(device.list_udids())
        if connected != self.connected:
            self.connected = connected
            self.set_enabled(connected)
            if connected:
                self.refresh()
            else:
                self.data = None
                self.youtube.set_library([], None)
                self.summary.clear()
                self.storage.reset()
                self.fill()
        if not connected:
            self.status.setText(tr("● Aucun iPod connecté — branchez-le en USB"))

    def refresh(self):
        def job(dev, worker):
            return collect_info(dev), sync.snapshot(dev)

        def then(result):
            info, self.data = result
            disk = info.get("disque") or {}
            total, free = disk.get("TotalDataCapacity", 0), disk.get("AmountDataAvailable", 0)
            self.status.setText(tr("● {name} connecté — iOS {version}").format(name=info.get('DeviceName'), version=info.get('ProductVersion')))
            self.storage.setMaximum(1000)
            self.storage.setValue(int((total - free) * 1000 / total) if total else 0)
            songs = max(free - collection.RESERVE, 0) // collection.estimate_bytes([{"duree": ""}])
            space = tr("{free} Go libres sur {total} Go (encore environ {songs} morceaux)").format(
                free=f"{free / 1e9:.2f}", total=f"{total / 1e9:.2f}",
                songs=songs) if total else tr("place libre inconnue")
            self.summary.setText(tr("{number} morceau(x) sur l'iPod — {space}").format(
                number=len(self.data["morceaux"]), space=space))
            self.youtube.set_library(self.data["morceaux"], free if total else None)
            self.fill()

        self.run(job, tr("Lecture de la bibliothèque…"), then)

    def change_view(self):
        albums = self.view.currentIndex() == 1
        self.table.setHorizontalHeaderLabels(
            ["", tr("Album"), tr("Artiste"), tr("Morceaux"), tr("Durée")] if albums else
            ["", tr("Titre"), tr("Artiste"), tr("Album"), tr("Durée")])
        self.table.clearSelection()
        self.fill()

    def fill(self):
        tracks = self.data["morceaux"] if self.data else []
        query = self.search.text().casefold()
        tracks = [t for t in tracks if query in " ".join(
            str(t[k] or "") for k in ("titre", "artiste", "album")).casefold()]
        if self.data:
            self.checked &= {t["pid"] for t in self.data["morceaux"]}
        if self.view.currentIndex() == 1:
            # Un album trouvé par la recherche reste entier : on le supprime ou l'exporte en bloc.
            found = {t["pid"] for t in tracks}
            entries = [(a["pids"], a["image"], a["duree_ms"],
                        [a["album"] or tr("Sans album"), a["artiste"], str(a["morceaux"])])
                       for a in collection.albums(self.data["morceaux"] if self.data else [])
                       if found & set(a["pids"])]
        else:
            entries = [([t["pid"]], t["image"], t["duree_ms"],
                        [t["titre"], t["artiste"] or "", t["album"] or ""]) for t in tracks]
        self.rows = [pids for pids, *_ in entries]
        self.table.blockSignals(True)
        self.table.setRowCount(len(entries))
        for row, (pids, image, duration, texts) in enumerate(entries):
            seconds = int(duration // 1000)
            values = ["", *texts, f"{seconds // 60}:{seconds % 60:02d}"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                    number = len(self.checked.intersection(pids))
                    item.setCheckState(Qt.Checked if number == len(pids) else
                                       Qt.PartiallyChecked if number else Qt.Unchecked)
                    data = self.data["vignettes"].get(image)
                    if data:
                        item.setIcon(thumbnail(data))
                self.table.setItem(row, column, item)
        self.table.blockSignals(False)
        self.update_delete()

    def activate(self, row):
        """Double-clic : ouvre l'album, ou modifie le morceau."""
        if self.view.currentIndex() == 0:
            return self.edit()
        title, artist = self.table.item(row, 1).text(), self.table.item(row, 2).text()
        first = next(t for t in self.data["morceaux"] if t["pid"] == self.rows[row][0])
        self.view.setCurrentIndex(0)
        self.search.setText(title if first["album"] else artist)

    def selected(self):
        """Les morceaux cochés ; à défaut, ceux des lignes surlignées."""
        if self.checked and self.data:
            return [t["pid"] for t in self.data["morceaux"] if t["pid"] in self.checked]
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return [pid for r in rows for pid in self.rows[r]]

    def check_changed(self, item):
        if item.column() == 0:
            pids = self.rows[item.row()]
            if item.checkState() == Qt.Checked:
                self.checked.update(pids)
            else:
                self.checked.difference_update(pids)
            self.update_delete()

    def set_checks(self, on):
        """Coche les morceaux affichés, ou décoche tout."""
        if on:
            self.checked.update(pid for pids in self.rows for pid in pids)
        else:
            self.checked.clear()
            self.table.clearSelection()
        self.fill()

    def update_delete(self):
        number = len(self.selected())
        self.delete_button.setText(tr("Supprimer ({number})").format(number=number) if number > 1 else tr("Supprimer"))
        self.count.setText(tr("{number} coché(s)").format(number=len(self.checked)) if self.checked else "")

    def change(self, action, message):
        """Lance une écriture sur l'iPod puis relit la bibliothèque."""
        def job(dev, worker):
            action(dev, collect_info(dev), worker)

        self.run(job, message, lambda _: self.refresh())

    def journal_line(self, text):
        self.journal.appendPlainText(text)

    def send_downloads(self):
        """Envoie sur l'iPod ce que la file d'attente a fini de télécharger."""
        queue = self.youtube.queue
        self.youtube.refresh_queue()
        if self.busy() or not self.connected:
            return
        batch = queue.take_batch()
        if not batch:
            return
        paths = [j.path for j in batch]

        def job(dev, worker):
            sync.add_files(dev, collect_info(dev), paths, log=worker.log.emit,
                           progress=worker.report)

        def then(_):
            queue.finish(batch)
            self.refresh()

        self.run(job, tr("Envoi de {number} morceau(x) vers l'iPod…").format(number=len(batch)), then,
                 failed=lambda error: queue.finish(batch, error))

    # --- actions ----------------------------------------------------------
    def add(self, paths):
        if paths and self.connected:
            self.change(lambda d, i, w: sync.add_files(
                d, i, paths, log=w.log.emit, progress=w.report), tr("Ajout de {number} fichier(s)…").format(number=len(paths)))

    def choose(self):
        pattern = " ".join(f"*{e}" for e in AUDIO)
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Ajouter de la musique"), "", f"Audio ({pattern})")
        self.add(paths)

    def dragEnterEvent(self, event):
        if self.connected and not self.busy() and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls()]
        self.add([p for p in paths if p.lower().endswith(AUDIO)])

    def delete(self):
        pids = self.selected()
        if not pids:
            return
        titles = [t["titre"] for t in self.data["morceaux"] if t["pid"] in set(pids)]
        shown = "\n".join(f"• {t}" for t in titles[:10])
        if len(titles) > 10:
            shown += tr("\n… et {number} autre(s)").format(number=len(titles) - 10)
        if QMessageBox.question(
                self, tr("Supprimer"), tr(
                    "Supprimer définitivement {number} morceau(x) de l'iPod ?\n\n{titles}\n\n"
                    "Les fichiers audio ne sont pas sauvegardés : exportez-les d'abord si besoin."
                ).format(number=len(pids), titles=shown)) == QMessageBox.Yes:
            self.change(lambda d, i, w: sync.remove_tracks(d, i, pids, log=w.log.emit), tr("Suppression…"))

    def cover(self):
        pids = self.selected()
        if not pids:
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Choisir une pochette"), "",
                                              tr("Images (*.jpg *.jpeg *.png)"))
        if path:
            self.change(lambda d, i, w: sync.set_cover(d, i, path, pids, log=w.log.emit),
                        tr("Envoi de la pochette…"))

    def export(self):
        pids = self.selected()
        if not pids:
            return
        dest = QFileDialog.getExistingDirectory(self, tr("Exporter vers"))
        if dest:
            self.run(lambda d, w: sync.export_tracks(d, pids, dest, log=w.log.emit,
                                                     progress=w.report), tr("Export…"))

    def edit(self):
        pids = self.selected()
        if len(pids) != 1 or self.busy():
            return
        current = next(t for t in self.data["morceaux"] if t["pid"] == pids[0])
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Modifier le morceau"))
        form = QFormLayout(dialog)
        form.addRow(QLabel(tr("Laissez vide un champ à ne pas changer.")))
        hints = {"title": current["titre"], "artist": current["artiste"], "album": current["album"]}
        edits = {}
        for label, field in FIELDS:
            edits[field] = QLineEdit(placeholderText=hints.get(field) or "")
            form.addRow(label, edits[field])
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(dialog.accept)
        box.rejected.connect(dialog.reject)
        form.addRow(box)
        if dialog.exec() != QDialog.Accepted:
            return
        changes = {}
        for field, edit in edits.items():
            text = edit.text().strip()
            if not text:
                continue
            if field == "released":
                day = QDate.fromString(text, "dd/MM/yyyy")
                if not day.isValid():
                    QMessageBox.warning(self, "iPod Sync", tr("La date s'écrit JJ/MM/AAAA."))
                    return
                changes["released"] = day.toString("yyyy-MM-dd")
                changes.setdefault("year", day.year())
            elif field in ("year", "track_number"):
                if not text.isdigit():
                    QMessageBox.warning(self, "iPod Sync", tr("L'année et la piste sont des nombres."))
                    return
                changes[field] = int(text)
            else:
                changes[field] = text
        if changes:
            self.change(lambda d, i, w: sync.edit_track(d, i, pids[0], changes, log=w.log.emit),
                        tr("Modification…"))

    def playlists(self):
        if not self.data:
            return
        pids, menu = self.selected(), QMenu(self)

        def save(name, content):
            self.change(lambda d, i, w: sync.save_playlist(d, i, name, content, log=w.log.emit),
                        tr("Mise à jour de la liste « {name} »…").format(name=name))

        def create():
            name, ok = QInputDialog.getText(self, tr("Nouvelle liste"), tr("Nom de la liste :"))
            if ok and name.strip():
                save(name.strip(), pids)

        menu.addAction(tr("Nouvelle liste avec la sélection…"), create)
        for playlist in self.data["listes"]:
            name, content = playlist["nom"], playlist["morceaux"]
            sub = menu.addMenu(f"{name} ({len(content)})")
            sub.addAction(tr("Ajouter la sélection"), lambda n=name, c=content: save(
                n, c + [p for p in pids if p not in c]))
            sub.addAction(tr("Retirer la sélection"), lambda n=name, c=content: save(
                n, [p for p in c if p not in pids]))
            sub.addAction(tr("Supprimer la liste"), lambda n=name: self.change(
                lambda d, i, w: sync.delete_playlist(d, i, n, log=w.log.emit), tr("Suppression…")))
        button = self.sender()
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def closeEvent(self, event):
        if self.busy():
            QMessageBox.information(self, "iPod Sync", tr("Attendez la fin de l'opération en cours."))
            event.ignore()
            return
        left = self.youtube.queue.active()
        if left and QMessageBox.question(
                self, "iPod Sync", tr("{number} morceau(x) pas encore envoyé(s). Quitter quand même ?").format(number=left)
                ) != QMessageBox.Yes:
            event.ignore()
            return
        self.youtube.shutdown()


def main():
    app = QApplication(sys.argv)
    translator = QTranslator(app)  # boutons standard de Qt (Oui, Non, Annuler)
    if LANG == "fr" and translator.load("qtbase_fr", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
    window = Window()
    window.show()
    window.check_update()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
