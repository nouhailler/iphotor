"""Bibliothèques Photos 5 et suivantes (macOS 10.15+, base Photos.sqlite) — lecture partielle, EXPÉRIMENTALE.

La base (Core Data) change d'une version de macOS à l'autre : les noms de tables et de colonnes
sont donc DÉTECTÉS (ZASSET ou ZGENERICASSET, table de jointure Z_<n>ASSETS…). La base est copiée
dans le cache avec son journal WAL avant lecture : l'original n'est jamais ouvert.

Lu : photos et vidéos (hors corbeille), légende, date, favoris, albums, dossiers, moments
(→ événements). Fichiers : originals/<répertoire>/<nom> ; version retouchée resources/renders/… ;
miniature resources/derivatives/… (s'ils existent). Non lu : visages, mots-clés, albums
intelligents, bibliothèque partagée iCloud.

Produit les mêmes structures que le lecteur Photos 1 à 4 d'iphotor (photos(), rolls(), albums()).
"""

from __future__ import annotations

import os
import re
from typing import Callable, Iterable, Optional

from . import storage

ALBUM_BASE = 40_000_000
MOMENT_BASE = 50_000_000
SPECIAL_BASE = 60_000_000

KIND_USER_ALBUM, KIND_FOLDER, KIND_ROOT_FOLDER = 2, 4000, 3999


class Photos5Parser:
    def __init__(self, root: str, workdir: str, assert_outside: Callable[[str], None]):
        self.root = root
        self.workdir = workdir
        self.assert_outside = assert_outside
        self.warnings: list[str] = []
        self.archive_path = ""
        self.app_version = "Photos 5+ (lecture expérimentale)"
        self._photos: list[dict] = []
        self._rolls: list[dict] = []
        self._albums: list[dict] = []
        self._dircache: dict[str, dict[str, list[str]]] = {}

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
            self._read_assets(con, t, asset)
            self._read_moments(con, t)
            self._read_albums(con, t, asset)

    def _find(self, rel_dir: str, uuid: str, prefer: tuple) -> str:
        """Fichier de resources/<…>/<dir> commençant par l'UUID (liste mise en cache par dossier)."""
        names = self._dircache.setdefault(rel_dir, {})
        if not names and rel_dir not in getattr(self, "_scanned", set()):
            self.__dict__.setdefault("_scanned", set()).add(rel_dir)
            try:
                for n in os.listdir(os.path.join(self.root, rel_dir)):
                    names.setdefault(n[:36], []).append(n)
            except OSError:
                pass
        cands = names.get(uuid, [])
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
        for col, alias in (("ZDIRECTORY", "dir"), ("ZDATECREATED", "created"), ("ZMODIFICATIONDATE", "modified"),
                           ("ZFAVORITE", "fav"), ("ZTRASHEDSTATE", "trashed"), ("ZHIDDEN", "hidden"),
                           ("ZKIND", "kind"), ("ZMOMENT", "moment"), ("ZHASADJUSTMENTS", "adjusted")):
            sel.append(f"a.{col} AS {alias}" if col in c else f"NULL AS {alias}")
        join = ""
        if "ZADDITIONALASSETATTRIBUTES" in t:
            ac = storage.columns(con, "ZADDITIONALASSETATTRIBUTES")
            fk = "ZASSET" if "ZASSET" in ac else None
            if fk:
                join = f" LEFT JOIN ZADDITIONALASSETATTRIBUTES x ON x.{fk} = a.Z_PK"
                sel.append("x.ZTITLE AS title" if "ZTITLE" in ac else "NULL AS title")
                sel.append("x.ZORIGINALFILENAME AS ofname" if "ZORIGINALFILENAME" in ac else "NULL AS ofname")
        if not join:
            sel += ["NULL AS title", "NULL AS ofname"]
        if "ZTITLE" in c and not join:
            sel[-2] = "a.ZTITLE AS title"
        rows = con.execute(f"SELECT {', '.join(sel)} FROM {asset} a{join}").fetchall()
        self._fav: list[int] = []
        skipped = 0
        for r in rows:
            if r["trashed"]:
                skipped += 1
                continue
            d = r["dir"] or ""
            orig = f"originals/{d}/{r['fname']}" if d else f"originals/{r['fname']}"
            render = self._find(f"resources/renders/{d}", r["uuid"], ("_1_201_a", "_1_202_a", "_1_201")) \
                if r["adjusted"] else ""
            thumb = self._find(f"resources/derivatives/{d}", r["uuid"], ("_1_105_c", "_1_102_o", "_1_100_o"))
            title = (r["title"] or "").strip()
            name = r["ofname"] or r["fname"]
            self._photos.append({
                "id": r["pk"], "guid": r["uuid"], "caption": title or os.path.splitext(name)[0],
                "comment": "", "rating": 0, "roll_id": (MOMENT_BASE + r["moment"]) if r["moment"] else None,
                "media_type": "Movie" if r["kind"] == 1 else "Image",
                "image_path": render or orig, "original_path": orig if render else "", "thumb_path": thumb,
                "date": r["created"], "mod_date": r["modified"], "filename": name,
            })
            if r["fav"]:
                self._fav.append(r["pk"])
        if skipped:
            self.warnings.append(f"{skipped} élément(s) dans la corbeille de Photos ignoré(s).")
        self._ids = {p["id"] for p in self._photos}

    def _read_moments(self, con, t: set) -> None:
        if "ZMOMENT" not in t:
            return
        mc = storage.columns(con, "ZMOMENT")
        title = "ZTITLE" if "ZTITLE" in mc else None
        start = "ZSTARTDATE" if "ZSTARTDATE" in mc else None
        keys: dict[int, list[int]] = {}
        for p in self._photos:
            if p["roll_id"]:
                keys.setdefault(p["roll_id"], []).append(p["id"])
        for r in con.execute(f"SELECT Z_PK, ZUUID, {title or 'NULL'}, {start or 'NULL'} FROM ZMOMENT"):
            rid = MOMENT_BASE + r[0]
            k = keys.get(rid)
            if not k:
                continue
            dates = [p["date"] for p in self._photos if p["roll_id"] == rid and p["date"] is not None]
            date = r[3] if r[3] is not None else (min(dates) if dates else None)
            name = (r[2] or "").strip() or _day_label(date)
            self._rolls.append({"roll_id": rid, "uuid": r[1] or f"moment-{r[0]}", "name": name, "date": date,
                                "keys": k})
        self._rolls.sort(key=lambda r: (r["date"] or 0, r["roll_id"]))

    def _join_table(self, con, t: set) -> Optional[tuple]:
        for name in sorted(t):
            if re.fullmatch(r"Z_\d+ASSETS", name):
                cols = storage.columns(con, name)
                alb = next((c for c in cols if re.fullmatch(r"Z_\d+ALBUMS", c)), None)
                ast = next((c for c in cols if re.fullmatch(r"Z_\d+ASSETS", c)), None)
                order = next((c for c in cols if c.startswith("Z_FOK_")), None)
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
            kinds = {r[0]: r[2] for r in rows}
            folders = {r[0] for r in rows if r[2] == KIND_FOLDER and not r[4]}
            for r in rows:
                pk, title, kind, parent, trashed, uuid = r
                if trashed or kind not in (KIND_USER_ALBUM, KIND_FOLDER):
                    continue
                par = ALBUM_BASE + parent if parent in folders else None
                if kind == KIND_FOLDER:
                    out.append({"id": ALBUM_BASE + pk, "name": (title or "(sans nom)").strip(), "raw_type": "Folder",
                                "parent_id": par, "guid": uuid or "", "date": None, "keys": []})
                else:
                    out.append({"id": ALBUM_BASE + pk, "name": (title or "(sans nom)").strip(), "raw_type": "Regular",
                                "parent_id": par, "guid": uuid or "", "date": None, "keys": members.get(pk, [])})
        if self._fav:
            out.append({"id": SPECIAL_BASE + 1, "name": "Favoris", "raw_type": "Flagged", "parent_id": None,
                        "guid": "favorites", "date": None, "keys": self._fav})
        for r in self._rolls:
            out.append({"id": r["roll_id"], "name": r["name"], "raw_type": "Event", "parent_id": None,
                        "guid": r["uuid"], "date": r["date"], "keys": r["keys"]})
        for pos, a in enumerate(out):
            a.update(position=pos, xml_count=None)
        self._albums = out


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
