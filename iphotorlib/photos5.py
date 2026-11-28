"""Bibliothèques Photos 5 à 10 et suivantes (macOS 10.15 Catalina → macOS 15 Sequoia, base Photos.sqlite).

La base (Core Data) change d'une version de macOS à l'autre : les noms de tables et de colonnes
sont donc DÉTECTÉS (ZGENERICASSET en Photos 5, ZASSET ensuite ; table de jointure Z_<n>ASSETS dont
le numéro varie ; colonnes ZASSET / ZASSETFORFACE des visages…). La version exacte est lue dans
Z_METADATA (clé PLModelVersion). La base est copiée dans le cache avec son journal WAL avant
lecture : l'original n'est jamais ouvert.

Lu : photos et vidéos (hors corbeille et hors photos masquées), titre, description, date, favoris,
coordonnées GPS (ZLATITUDE / ZLONGITUDE, −180 = aucune : utiles quand l'original est dans iCloud),
albums, dossiers, moments (→ événements), photothèque partagée iCloud (Photos 8+), photos dont
l'original n'est que dans iCloud (« Optimiser le stockage » : l'aperçu local est affiché).
Fichiers : originals/<répertoire>/<nom> ; version retouchée resources/renders/… ; aperçus
resources/derivatives/…. Mots-clés et personnes : voir applemeta (menu Informations Apple).
Non lu : albums intelligents, albums partagés, souvenirs.

Live Photos et paires RAW+JPEG forment déjà UN seul élément dans ces bases (le fichier vidéo ou
RAW est une ressource secondaire) : une seule vignette par photo, sans traitement particulier.

Produit les mêmes structures que le lecteur Photos 1 à 4 d'iphotor (photos(), rolls(), albums()).
"""

from __future__ import annotations

import os
import plistlib
import re
from typing import Callable, Iterable, Optional

from . import storage

ALBUM_BASE = 40_000_000
MOMENT_BASE = 50_000_000
SPECIAL_BASE = 60_000_000

KIND_USER_ALBUM, KIND_FOLDER, KIND_ROOT_FOLDER = 2, 4000, 3999

# Version de l'app Photos d'après PLModelVersion (Z_METADATA) : 13xxx = Photos 5, 14xxx = Photos 6…
MACOS_OF = {5: "macOS 10.15 Catalina", 6: "macOS 11 Big Sur", 7: "macOS 12 Monterey", 8: "macOS 13 Ventura",
            9: "macOS 14 Sonoma", 10: "macOS 15 Sequoia"}
TESTED_VERSIONS = range(5, 11)

# Aperçus locaux, du plus grand au plus petit (nommage des fichiers de resources/derivatives)
DERIVATIVE_PREF = ("_1_105_c", "_1_102_o", "_1_100_o", "_1_201_a", "_4_5005_c")


def version_from_model(model: Optional[int]) -> Optional[int]:
    """Numéro de version de Photos (5, 6…) d'après PLModelVersion, ou None si inconnu."""
    if not isinstance(model, int) or model < 13000:
        return None
    return model // 1000 - 8


def version_label(version: Optional[int], asset_table: str = "") -> str:
    if version is None:
        return "Photos 5" if asset_table == "ZGENERICASSET" else "Photos 6 ou plus récent (version non identifiée)"
    if version in MACOS_OF:
        return f"Photos {version} ({MACOS_OF[version]})"
    return f"Photos {version} (version plus récente que Photos 10 : lecture non vérifiée)"


class Photos5Parser:
    def __init__(self, root: str, workdir: str, assert_outside: Callable[[str], None]):
        self.root = root
        self.workdir = workdir
        self.assert_outside = assert_outside
        self.warnings: list[str] = []
        self.archive_path = ""
        self.version: Optional[int] = None
        self.model_version: Optional[int] = None
        self.app_version = "Photos 5+"
        self._photos: list[dict] = []
        self._rolls: list[dict] = []
        self._albums: list[dict] = []
        self._fav: list[int] = []
        self._cloud: list[int] = []
        self._shared: list[int] = []
        self._listing: dict[str, dict[str, list[str]]] = {}

    # -- interface commune ----------------------------------------------------------
    def photos(self) -> Iterable[dict]:
        return iter(self._photos)

    def rolls(self) -> list[dict]:
        return self._rolls

    def albums(self) -> list[dict]:
        return self._albums

    def cleanup(self) -> None:
        pass

    # -- lecture ----------------------------------------------------------------------
    def load(self) -> None:
        db = os.path.join(self.root, "database", "Photos.sqlite")
        if not os.path.isfile(db):
            raise FileNotFoundError("database/Photos.sqlite introuvable")
        self.assert_outside(self.workdir)
        with storage.SourceDBCopy(db, self.workdir, [self.root]) as con:
            t = storage.tables(con)
            asset = "ZASSET" if "ZASSET" in t else ("ZGENERICASSET" if "ZGENERICASSET" in t else None)
            if asset is None:
                raise ValueError("Base Photos.sqlite non reconnue (table ZASSET / ZGENERICASSET absente).")
            self._read_version(con, t, asset)
            self._read_assets(con, t, asset)
            self._read_moments(con, t)
            self._read_albums(con, t, asset)

    def _read_version(self, con, t: set, asset: str) -> None:
        if "Z_METADATA" in t:
            try:
                for (blob,) in con.execute("SELECT Z_PLIST FROM Z_METADATA"):
                    if blob:
                        model = plistlib.loads(bytes(blob)).get("PLModelVersion")
                        if isinstance(model, int):
                            self.model_version = model
                            break
            except Exception:       # plist illisible : la version reste inconnue
                pass
        self.version = version_from_model(self.model_version)
        self.app_version = version_label(self.version, asset)
        if self.version is not None and self.version not in TESTED_VERSIONS:
            self.warnings.append(f"{self.app_version} : schéma postérieur aux versions prises en charge, "
                                 "certaines informations peuvent manquer.")

    def _names(self, rel_dir: str) -> dict[str, list[str]]:
        """Fichiers d'un dossier de la bibliothèque, groupés par UUID (36 premiers caractères) ; mis en cache."""
        names = self._listing.get(rel_dir)
        if names is None:
            names = {}
            try:
                for n in os.listdir(os.path.join(self.root, rel_dir)):
                    names.setdefault(n[:36], []).append(n)
            except OSError:
                pass
            self._listing[rel_dir] = names
        return names

    def _exists(self, rel_dir: str, fname: str) -> bool:
        return fname in self._names(rel_dir).get(fname[:36], ())

    def _find(self, rel_dir: str, uuid: str, prefer: tuple) -> str:
        """Fichier de <rel_dir> commençant par l'UUID, selon l'ordre de préférence des suffixes."""
        cands = self._names(rel_dir).get(uuid, [])
        for suffix in prefer:
            for n in cands:
                if suffix in n:
                    return f"{rel_dir}/{n}"
        return f"{rel_dir}/{cands[0]}" if cands else ""

    def _read_assets(self, con, t: set, asset: str) -> None:
        c = storage.columns(con, asset)
        need = {"Z_PK", "ZUUID", "ZFILENAME"}
        if not need <= c:
            raise ValueError(f"Colonnes inattendues dans {asset} : {sorted(need - c)} absentes.")
        sel = ["a.Z_PK AS pk", "a.ZUUID AS uuid", "a.ZFILENAME AS fname"]
        share_col = next((x for x in ("ZLIBRARYSCOPESHARESTATE", "ZLIBRARYSCOPE") if x in c), None)
        for col, alias in (("ZDIRECTORY", "dir"), ("ZDATECREATED", "created"), ("ZMODIFICATIONDATE", "modified"),
                           ("ZFAVORITE", "fav"), ("ZTRASHEDSTATE", "trashed"), ("ZHIDDEN", "hidden"),
                           ("ZKIND", "kind"), ("ZMOMENT", "moment"), ("ZHASADJUSTMENTS", "adjusted"),
                           ("ZLATITUDE", "lat"), ("ZLONGITUDE", "lon"),
                           (share_col or "-", "shared")):
            sel.append(f"a.{col} AS {alias}" if col in c else f"NULL AS {alias}")
        join = ""
        ac = storage.columns(con, "ZADDITIONALASSETATTRIBUTES") if "ZADDITIONALASSETATTRIBUTES" in t else set()
        if "ZASSET" in ac:
            join = " LEFT JOIN ZADDITIONALASSETATTRIBUTES x ON x.ZASSET = a.Z_PK"
            sel.append("x.ZTITLE AS title" if "ZTITLE" in ac else "NULL AS title")
            sel.append("x.ZORIGINALFILENAME AS ofname" if "ZORIGINALFILENAME" in ac else "NULL AS ofname")
            dc = storage.columns(con, "ZASSETDESCRIPTION") if "ZASSETDESCRIPTION" in t else set()
            if "ZASSETDESCRIPTION" in ac and "ZLONGDESCRIPTION" in dc:
                join += " LEFT JOIN ZASSETDESCRIPTION d ON d.Z_PK = x.ZASSETDESCRIPTION"
                sel.append("d.ZLONGDESCRIPTION AS descr")
            elif "ZASSET" in dc and "ZLONGDESCRIPTION" in dc:
                join += " LEFT JOIN ZASSETDESCRIPTION d ON d.ZASSET = a.Z_PK"
                sel.append("d.ZLONGDESCRIPTION AS descr")
            else:
                sel.append("NULL AS descr")
        else:
            sel += ["a.ZTITLE AS title" if "ZTITLE" in c else "NULL AS title", "NULL AS ofname", "NULL AS descr"]
        rows = con.execute(f"SELECT {', '.join(sel)} FROM {asset} a{join}").fetchall()
        trashed = hidden = 0
        seen: set[int] = set()
        for r in rows:
            if r["pk"] in seen:          # jointure 1-n inattendue : une seule ligne par photo
                continue
            seen.add(r["pk"])
            if r["trashed"]:
                trashed += 1
                continue
            if r["hidden"]:
                hidden += 1
                continue
            d = r["dir"] or ""
            odir = f"originals/{d}" if d else "originals"
            orig = f"{odir}/{r['fname']}"
            render = self._find(f"resources/renders/{d}", r["uuid"], ("_1_201_a", "_1_202_a", "_1_201")) \
                if r["adjusted"] else ""
            preview = self._find(f"resources/derivatives/{d}", r["uuid"], DERIVATIVE_PREF)
            thumb = preview or self._find(f"resources/derivatives/masters/{d}", r["uuid"], ("_4_5005_c",))
            local = self._exists(odir, r["fname"])
            if render:
                image, original = render, orig
            elif local or not preview:
                image, original = orig, ""
            else:                        # original seulement dans iCloud : on affiche l'aperçu local
                image, original = preview, orig
            if not local:
                self._cloud.append(r["pk"])
            title = (r["title"] or "").strip()
            name = r["ofname"] or r["fname"]
            self._photos.append({
                "id": r["pk"], "guid": r["uuid"], "caption": title or os.path.splitext(name)[0],
                "comment": (r["descr"] or "").strip(), "rating": 0,
                "roll_id": (MOMENT_BASE + r["moment"]) if r["moment"] else None,
                "media_type": "Movie" if r["kind"] == 1 else "Image",
                "image_path": image, "original_path": original, "thumb_path": thumb,
                "date": r["created"], "mod_date": r["modified"], "filename": name,
                "gps": _gps(r["lat"], r["lon"]),
            })
            if r["fav"]:
                self._fav.append(r["pk"])
            if r["shared"]:
                self._shared.append(r["pk"])
        if trashed:
            self.warnings.append(f"{trashed} élément(s) dans la corbeille de Photos ignoré(s).")
        if hidden:
            self.warnings.append(f"{hidden} élément(s) masqué(s) dans Photos ignoré(s) (comme dans Photos).")
        if self._cloud:
            self.warnings.append(f"{len(self._cloud)} élément(s) dont l'original n'est que dans iCloud "
                                 "(« Optimiser le stockage ») : l'aperçu local est affiché quand il existe.")
        self._ids = {p["id"] for p in self._photos}

    def _read_moments(self, con, t: set) -> None:
        if "ZMOMENT" not in t:
            return
        mc = storage.columns(con, "ZMOMENT")
        title = "ZTITLE" if "ZTITLE" in mc else None
        start = "ZSTARTDATE" if "ZSTARTDATE" in mc else None
        keys: dict[int, list[int]] = {}
        dates: dict[int, list[float]] = {}
        for p in self._photos:
            if p["roll_id"]:
                keys.setdefault(p["roll_id"], []).append(p["id"])
                if p["date"] is not None:
                    dates.setdefault(p["roll_id"], []).append(p["date"])
        for r in con.execute(f"SELECT Z_PK, ZUUID, {title or 'NULL'}, {start or 'NULL'} FROM ZMOMENT"):
            rid = MOMENT_BASE + r[0]
            k = keys.get(rid)
            if not k:
                continue
            ds = dates.get(rid)
            date = r[3] if r[3] is not None else (min(ds) if ds else None)
            name = (r[2] or "").strip() or _day_label(date)
            self._rolls.append({"roll_id": rid, "uuid": r[1] or f"moment-{r[0]}", "name": name, "date": date,
                                "keys": k})
        self._rolls.sort(key=lambda r: (r["date"] or 0, r["roll_id"]))

    def _join_table(self, con, t: set) -> Optional[tuple]:
        """Table albums ↔ photos : Z_<n>ASSETS avec colonnes Z_<n>ALBUMS et Z_<m>ASSETS (numéros variables)."""
        for name in sorted(t):
            if re.fullmatch(r"Z_\d+ASSETS", name):
                cols = storage.columns(con, name)
                alb = next((c for c in sorted(cols) if re.fullmatch(r"Z_\d+ALBUMS", c)), None)
                ast = next((c for c in sorted(cols) if re.fullmatch(r"Z_\d+ASSETS", c)), None)
                order = next((c for c in sorted(cols) if c.startswith("Z_FOK_")), None)
                if alb and ast:
                    return name, alb, ast, order
        return None

    def _read_albums(self, con, t: set, asset: str) -> None:
        out: list[dict] = []
        if "ZGENERICALBUM" in t:
            gc = storage.columns(con, "ZGENERICALBUM")
            j = self._join_table(con, t)
            members: dict[int, list[int]] = {}
            if j:
                name, alb, ast, order = j
                for r in con.execute(f"SELECT {alb}, {ast} FROM {name} ORDER BY {alb}, {order or ast}"):
                    if r[1] in self._ids:
                        members.setdefault(r[0], []).append(r[1])
            else:
                self.warnings.append("Table de jointure albums ↔ photos introuvable : albums vides.")
            sel = ["Z_PK", "ZTITLE" if "ZTITLE" in gc else "NULL", "ZKIND" if "ZKIND" in gc else "NULL",
                   "ZPARENTFOLDER" if "ZPARENTFOLDER" in gc else "NULL",
                   "ZTRASHEDSTATE" if "ZTRASHEDSTATE" in gc else "0", "ZUUID" if "ZUUID" in gc else "NULL"]
            rows = con.execute(f"SELECT {', '.join(sel)} FROM ZGENERICALBUM").fetchall()
            folders = {r[0] for r in rows if r[2] == KIND_FOLDER and not r[4]}
            for r in rows:
                pk, title, kind, parent, trashed, uuid = r
                if trashed or kind not in (KIND_USER_ALBUM, KIND_FOLDER):
                    continue
                par = ALBUM_BASE + parent if parent in folders else None
                out.append({"id": ALBUM_BASE + pk, "name": (title or "(sans nom)").strip(),
                            "raw_type": "Folder" if kind == KIND_FOLDER else "Regular",
                            "parent_id": par, "guid": uuid or "", "date": None,
                            "keys": [] if kind == KIND_FOLDER else members.get(pk, [])})
        for n, (label, guid, keys) in enumerate((("Favoris", "favorites", self._fav),
                                                 ("Photothèque partagée", "sharedLibrary", self._shared),
                                                 ("Originaux dans iCloud", "cloudOnly", self._cloud)), start=1):
            if keys:
                out.append({"id": SPECIAL_BASE + n, "name": label, "raw_type": "Flagged" if n == 1 else guid,
                            "parent_id": None, "guid": guid, "date": None, "keys": keys})
        for r in self._rolls:
            out.append({"id": r["roll_id"], "name": r["name"], "raw_type": "Event", "parent_id": None,
                        "guid": r["uuid"], "date": r["date"], "keys": r["keys"]})
        for pos, a in enumerate(out):
            a.update(position=pos, xml_count=None)
        self._albums = out


def _gps(lat, lon) -> Optional[tuple]:
    """Coordonnées enregistrées par Photos (−180 = aucune), ou None si absentes ou hors limites."""
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if lat == -180.0 or lon == -180.0 or not (-90 <= lat <= 90 and -180 < lon <= 180) or (lat == 0 and lon == 0):
        return None
    return lat, lon


def _day_label(date) -> str:
    import datetime as _dt
    if date is None:
        return "Moment sans date"
    try:
        d = _dt.datetime(2001, 1, 1) + _dt.timedelta(seconds=float(date))
        months = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
        return f"{d.day} {months[d.month - 1]} {d.year}"
    except (OverflowError, ValueError):
        return "Moment"
