"""Fond de carte OpenStreetMap (2.9.3) : tuiles 256 px en projection Web Mercator, sans Tkinter.

- Les tuiles sont téléchargées depuis tile.openstreetmap.org en arrière-plan (2 connexions au plus,
  comme le demandent les règles d'usage d'OpenStreetMap), avec un User-Agent qui identifie l'application.
- Chaque tuile est conservée dans le cache d'iphotor (``<cache>/tuiles/z/x/y.png``) et n'est plus jamais
  redemandée tant qu'elle a moins de TILE_MAX_AGE jours : une zone déjà vue reste affichable hors ligne.
- La carte demande les tuiles des zones affichées ; le préchargement vidéo est explicite, limité et ne
  concerne que les tuiles de son plan.
- Données cartographiques © les contributeurs d'OpenStreetMap (licence ODbL) : la carte l'affiche.

Ce module ne lit ni n'écrit jamais dans une bibliothèque : seulement dans son propre dossier de cache.
"""

from __future__ import annotations

import math
import os
import queue
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import CancelledError, ThreadPoolExecutor, as_completed
from typing import Optional

TILE_SIZE = 256
MIN_ZOOM, MAX_ZOOM = 1, 18
TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
TILE_MAX_AGE = 30 * 86400
ATTRIBUTION = "© les contributeurs d'OpenStreetMap"
MAX_LAT = 85.05112878
MAX_PRELOAD_TILES = 1000       # garde-fou contre un téléchargement massif depuis le dialogue de la vidéo
_DOWNLOAD_SLOTS = threading.Semaphore(2)  # carte et préchargement partagent les deux connexions


# -- projection Web Mercator (coordonnées « monde » en pixels au niveau de zoom z) -------------------

def world_size(z: float) -> float:
    return TILE_SIZE * (2 ** z)


def to_world(lat: float, lon: float, z: float) -> tuple[float, float]:
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    n = world_size(z)
    x = (lon + 180.0) / 360.0 * n
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def from_world(x: float, y: float, z: float) -> tuple[float, float]:
    n = world_size(z)
    lon = x / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lat, lon


def fit_zoom(lat0: float, lat1: float, lon0: float, lon1: float, w: int, h: int, pad: int = 40) -> int:
    """Plus grand zoom entier où la zone [lat0, lat1] x [lon0, lon1] tient dans w x h."""
    for z in range(MAX_ZOOM, MIN_ZOOM - 1, -1):
        x0, y0 = to_world(lat1, lon0, z)
        x1, y1 = to_world(lat0, lon1, z)
        if x1 - x0 <= max(1, w - 2 * pad) and y1 - y0 <= max(1, h - 2 * pad):
            return z
    return MIN_ZOOM


def child_tiles(z: int, x: int, y: int) -> list[tuple[int, int, int]]:
    """V4 : les quatre tuiles du zoom z+1 qui couvrent la tuile (z, x, y), dans l'ordre
    haut-gauche, haut-droite, bas-gauche, bas-droite. Assemblées (512 px), elles donnent une tuile nette
    pour les écrans haute densité au lieu d'une tuile 256 px agrandie."""
    return [(z + 1, 2 * x + i, 2 * y + j) for j in (0, 1) for i in (0, 1)]


def cache_usage(cache_dir: str) -> tuple[int, int]:
    """(nombre de tuiles, octets) du cache des tuiles."""
    n = size = 0
    for root, _dirs, files in os.walk(cache_dir):
        for name in files:
            if name.endswith(".png"):
                try:
                    size += os.path.getsize(os.path.join(root, name))
                    n += 1
                except OSError:
                    pass
    return n, size


def clear_cache(cache_dir: str) -> int:
    """Vide le cache des tuiles À LA DEMANDE de l'utilisateur (jamais automatiquement) ; renvoie le nombre
    de tuiles supprimées. Ne touche qu'aux fichiers .png sous cache_dir (le cache d'iphotor)."""
    removed = 0
    for root, _dirs, files in os.walk(cache_dir, topdown=False):
        for name in files:
            if name.endswith((".png", ".part")):
                try:
                    os.remove(os.path.join(root, name))
                    removed += name.endswith(".png")
                except OSError:
                    pass
        if root != cache_dir:
            try:
                os.rmdir(root)
            except OSError:
                pass
    return removed


# -- cache et téléchargement ------------------------------------------------------------------------

def tile_path(cache_dir: str, z: int, x: int, y: int) -> str:
    return os.path.join(cache_dir, str(z), str(x), f"{y}.png")


def download_tile(cache_dir: str, z: int, x: int, y: int, user_agent: str, timeout: int = 15,
                  cancel: Optional[threading.Event] = None) -> str:
    """Télécharge une tuile et la place atomiquement dans le cache, sans toucher aux sources."""
    with _DOWNLOAD_SLOTS:
        if cancel is not None and cancel.is_set():
            raise InterruptedError
        req = urllib.request.Request(TILE_URL.format(z=z, x=x, y=y), headers={"User-Agent": user_agent})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if not data.startswith(b"\x89PNG"):
            raise ValueError("réponse inattendue du serveur de tuiles")
        if cancel is not None and cancel.is_set():
            raise InterruptedError
        target = tile_path(cache_dir, z, x, y)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        tmp = f"{target}.{threading.get_ident()}.part"
        try:
            with open(tmp, "wb") as f:
                f.write(data)
            if cancel is not None and cancel.is_set():
                raise InterruptedError
            os.replace(tmp, target)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        return target


def preload_tiles(cache_dir: str, keys: list[tuple[int, int, int]], user_agent: str,
                  progress=None, cancel: Optional[threading.Event] = None, workers: int = 2) -> dict:
    """Précharge les tuiles ``(z, x, y)`` demandées, sans en télécharger d'autres.

    Deux connexions au maximum, comme pour la carte. Les tuiles déjà présentes sont comptées comme
    ``reused`` ; les erreurs sont collectées par tuile pour que les autres puissent continuer. Le
    résultat contient ``total``, ``done``, ``reused``, ``failed``, ``errors`` et ``cancelled``.
    """
    keys = sorted(set(keys))
    stats = {"total": len(keys), "done": 0, "reused": 0, "failed": 0, "errors": [], "cancelled": False}
    if not keys:
        return stats

    def one(key):
        if cancel is not None and cancel.is_set():
            raise InterruptedError
        z, x, y = key
        if os.path.isfile(tile_path(cache_dir, z, x, y)):
            return "reused", ""
        try:
            download_tile(cache_dir, z, x, y, user_agent, cancel=cancel)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            return "failed", str(getattr(exc, "reason", exc))
        return "done", ""

    with ThreadPoolExecutor(max_workers=max(1, min(2, int(workers or 1)))) as pool:
        futures = {}
        for key in keys:
            if cancel is not None and cancel.is_set():
                stats["cancelled"] = True
                break
            futures[pool.submit(one, key)] = key
        for future in as_completed(futures):
            key = futures[future]
            try:
                status, error = future.result()
            except InterruptedError:
                stats["cancelled"] = True
                for pending in futures:
                    pending.cancel()
                continue
            except CancelledError:
                stats["cancelled"] = True
                continue
            except Exception as exc:                 # une tuile ne doit pas interrompre les autres
                status, error = "failed", str(exc)
            if status == "done":
                stats["done"] += 1
            elif status == "reused":
                stats["reused"] += 1
            else:
                stats["failed"] += 1
                stats["errors"].append((key, error))
            processed = stats["done"] + stats["reused"] + stats["failed"]
            if progress:
                progress(processed, len(keys), key)
            if cancel is not None and cancel.is_set():
                stats["cancelled"] = True
                for pending in futures:
                    pending.cancel()
    return stats


class TileStore:
    """Tuiles en cache et file de téléchargement ; `done` reçoit (z, x, y) des tuiles arrivées."""

    def __init__(self, cache_dir: str, user_agent: str, workers: int = 2):
        self.dir = cache_dir
        self.user_agent = user_agent
        self.done: "queue.Queue[tuple[int, int, int]]" = queue.Queue()
        self.online = True
        self.error = ""
        self._wanted: "queue.LifoQueue[tuple[int, int, int]]" = queue.LifoQueue()   # les plus récentes d'abord
        self._pending: set = set()
        self._failed: dict = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        for k in range(workers):
            threading.Thread(target=self._run, daemon=True, name=f"tuiles-{k}").start()

    def path(self, z: int, x: int, y: int) -> str:
        return tile_path(self.dir, z, x, y)

    def cached(self, z: int, x: int, y: int) -> Optional[str]:
        p = self.path(z, x, y)
        return p if os.path.isfile(p) else None

    def request(self, z: int, x: int, y: int) -> None:
        """Demande une tuile absente du cache (ignoré si déjà demandée ou en échec récent)."""
        key = (z, x, y)
        with self._lock:
            if key in self._pending or time.time() - self._failed.get(key, 0) < 120:
                return
            self._pending.add(key)
        self._wanted.put(key)

    def forget_pending(self) -> None:
        """Abandonne les demandes pas encore commencées (la vue a changé)."""
        with self._lock:
            try:
                while True:
                    self._pending.discard(self._wanted.get_nowait())
            except queue.Empty:
                pass

    def close(self) -> None:
        self._stop.set()
        self.forget_pending()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                key = self._wanted.get(timeout=0.5)
            except queue.Empty:
                continue
            z, x, y = key
            ok = False
            try:
                if not self.cached(z, x, y):
                    self._download(z, x, y)
                ok = True
                self.online = True
            except (urllib.error.URLError, OSError, ValueError) as exc:
                self.online = False
                self.error = str(getattr(exc, "reason", exc))
            with self._lock:
                self._pending.discard(key)
                if not ok:
                    self._failed[key] = time.time()
            if ok:
                self.done.put(key)

    def _download(self, z: int, x: int, y: int) -> None:
        download_tile(self.dir, z, x, y, self.user_agent)

    def prune(self, max_age: int = TILE_MAX_AGE) -> None:
        """Supprime du cache les tuiles trop anciennes (appelé rarement)."""
        limit = time.time() - max_age
        for root, _dirs, files in os.walk(self.dir):
            for name in files:
                p = os.path.join(root, name)
                try:
                    if os.path.getmtime(p) < limit:
                        os.remove(p)
                except OSError:
                    pass
