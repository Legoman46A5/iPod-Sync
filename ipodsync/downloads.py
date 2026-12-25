"""File d'attente de téléchargements, indépendante de l'interface et de l'iPod."""
import concurrent.futures
import dataclasses
import pathlib
import shutil
import tempfile
import threading

WAITING, LOADING, READY, SENDING = "En attente", "Téléchargement", "Prêt", "Envoi vers l'iPod"
DONE, FAILED, CANCELLED = "Terminé", "Échec", "Annulé"
ACTIVE = (WAITING, LOADING, READY, SENDING)


class Cancelled(Exception):
    pass


@dataclasses.dataclass(eq=False)
class Job:
    song: dict
    state: str = WAITING
    percent: int = 0
    path: pathlib.Path = None
    error: str = ""
    folder: pathlib.Path = None
    cancel: threading.Event = dataclasses.field(default_factory=threading.Event)


class Queue:
    def __init__(self, download, workers=6, pause=3):
        """download(song, dossier, log, progress) -> chemin du fichier prêt."""
        self.download, self.jobs, self.lock = download, [], threading.Lock()
        self.pause = pause  # secondes avant le second essai
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="ipodsync-"))
        self.pool = concurrent.futures.ThreadPoolExecutor(workers)

    def add(self, songs):
        added = 0
        for song in songs:
            with self.lock:
                if any(j.song["id"] == song["id"] and j.state in ACTIVE for j in self.jobs):
                    continue
                job = Job(song)
                self.jobs.append(job)
            self.pool.submit(self._run, job)
            added += 1
        return added

    def _run(self, job):
        def progress(done, total):
            if job.cancel.is_set():
                raise Cancelled
            job.percent = int(done * 100 / total) if total else 0

        if job.cancel.is_set():
            return
        job.state = LOADING
        try:
            path = self._download(job, progress)
            if job.cancel.is_set():
                raise Cancelled
            job.path, job.percent, job.state = path, 100, READY
        except Exception as e:
            job.state = CANCELLED if job.cancel.is_set() else FAILED
            job.error = "" if job.cancel.is_set() else str(e)
            self._clean(job)

    def _download(self, job, progress):
        """Un échec de YouTube est souvent passager : un second essai avant d'abandonner."""
        for last in (False, True):
            job.folder = pathlib.Path(tempfile.mkdtemp(dir=self.root))
            try:
                return self.download(job.song, job.folder, lambda *_: None, progress)
            except Exception:
                if last or job.cancel.wait(self.pause):
                    raise
                self._clean(job)
                job.percent = 0

    def _clean(self, job):
        if job.folder:
            shutil.rmtree(job.folder, ignore_errors=True)

    def cancel(self, job):
        """Possible tant que l'écriture sur l'iPod n'a pas commencé."""
        if job.state in (WAITING, LOADING, READY):
            job.cancel.set()
            if job.state != LOADING:
                job.state = CANCELLED
                self._clean(job)

    def retry(self, job):
        if job.state in (FAILED, CANCELLED):
            job.cancel = threading.Event()
            job.state, job.percent, job.error, job.path = WAITING, 0, "", None
            self.pool.submit(self._run, job)

    def take_batch(self, size=10):
        """Lot à envoyer : quand tout est téléchargé, ou dès qu'un lot est plein."""
        ready = [j for j in self.jobs if j.state == READY]
        pending = any(j.state in (WAITING, LOADING) for j in self.jobs)
        if not ready or (pending and len(ready) < size):
            return []
        for job in ready[:size]:
            job.state = SENDING
        return ready[:size]

    def finish(self, batch, error=""):
        for job in batch:
            job.state, job.error = (FAILED, error) if error else (DONE, "")
            self._clean(job)

    def clear_finished(self):
        with self.lock:
            self.jobs = [j for j in self.jobs if j.state in ACTIVE]

    def active(self):
        return sum(j.state in ACTIVE for j in self.jobs)

    def shutdown(self):
        for job in self.jobs:
            job.cancel.set()
        self.pool.shutdown(wait=False, cancel_futures=True)
        shutil.rmtree(self.root, ignore_errors=True)
