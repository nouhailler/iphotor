"""Mots-clés, personnes (visages nommés) et lieux des bases Apple — lecture seule, schéma détecté.

Bases recherchées (selon la génération de bibliothèque) :
  - Photos 1 à 4 : database/photos.db (ou Library.apdb)
  - Photos 5 à 10 : database/Photos.sqlite (ZKEYWORD + table Z_<n>KEYWORDS ; ZPERSON + ZDETECTEDFACE,
                   colonnes ZASSET/ZPERSON ou ZASSETFORFACE/ZPERSONFORFACE selon la version ; lieux :
                   ZADDITIONALASSETATTRIBUTES.ZREVERSELOCATIONDATA, archive NSKeyedArchiver décodée)
  - iPhoto 9.x   : Database/apdb/Library.apdb, Database/apdb/Properties.apdb, Database/apdb/Faces.db
                   (et les mêmes noms directement dans Database/ pour certaines versions)

Chaque base est COPIÉE dans le cache (avec son journal WAL) avant d'être ouverte : l'original
n'est jamais ouvert par SQLite. Les tables et colonnes sont détectées ; une information absente
est simplement ignorée (rien n'est inventé). Les termes sont rattachés aux photos par l'UUID de
version (RKVersion.uuid) ou, pour Photos 5+, par ZASSET.ZUUID : c'est le GUID de l'index d'iphotor.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass, field
from typing import Iterable, Optional

from . import storage

CANDIDATES = [
    "database/Photos.sqlite", "database/photos.db", "database/Library.apdb",
    "Database/apdb/Library.apdb", "Database/apdb/Properties.apdb", "Database/apdb/Faces.db",
    "Database/Library.apdb", "Database/Properties.apdb", "Database/Faces.db",
]


@dataclass
class ImportResult:
    keywords: list = field(default_factory=list)    # (clé, mot-clé)
    persons: list = field(default_factory=list)     # (clé, personne)
    places: list = field(default_factory=list)      # (clé, lieu)
    sources: list = field(default_factory=list)     # bases lues
    notes: list = field(default_factory=list)       # informations / limites

    def summary(self) -> str:
        def n(rows):
            return len({v for _k, v in rows})
        return (f"{n(self.keywords)} mots-clés ({len(self.keywords)} associations), "
                f"{n(self.persons)} personnes ({len(self.persons)}), {n(self.places)} lieux ({len(self.places)})")


def find_databases(root: str) -> list[str]:
    out = []
    for rel in CANDIDATES:
        p = os.path.join(root, rel)
        try:
            if os.path.isfile(p) and os.path.getsize(p) > 0:
                out.append(p)
        except OSError:
            pass
    return out


def _first(cols: set, *names: str) -> Optional[str]:
    return next((n for n in names if n in cols), None)


def import_terms(root: str, workdir: str, protected: Iterable[str]) -> ImportResult:
    res = ImportResult()
    dbs = find_databases(root)
    if not dbs:
        res.notes.append("Aucune base Apple (Library.apdb, photos.db, Faces.db…) dans cette bibliothèque : "
                         "seules les informations d'AlbumData.xml sont disponibles.")
        return res
    protected = list(protected) + [root]
    version_uuid: dict[int, str] = {}           # RKVersion.modelId -> uuid
    master_versions: dict[int, list[str]] = {}  # RKMaster.modelId -> [uuid de version]
    master_uuid_versions: dict[str, list[str]] = {}
    pending_faces: list[tuple[str, str]] = []   # (masterUuid, nom) issus de Faces.db

    # La base contenant RKVersion d'abord (elle fournit la correspondance des identifiants)
    dbs.sort(key=lambda p: 0 if os.path.basename(p) in ("photos.db", "Library.apdb") else 1)
    if any(os.path.basename(p) == "Photos.sqlite" for p in dbs):
        # Photos 5+ : seule Photos.sqlite fait foi (photos.db n'y est plus qu'un reste de migration)
        dbs = [p for p in dbs if os.path.basename(p) == "Photos.sqlite"]
    for path in dbs:
        try:
            with storage.SourceDBCopy(path, workdir, protected) as con:
                t = storage.tables(con)
                res.sources.append(os.path.relpath(path, root).replace(os.sep, "/"))
                if "RKVersion" in t:
                    vc = storage.columns(con, "RKVersion")
                    mcol = _first(vc, "masterId")
                    for r in con.execute(f"SELECT modelId, uuid{', ' + mcol if mcol else ''} FROM RKVersion"):
                        version_uuid[r[0]] = r[1]
                        if mcol and r[2] is not None:
                            master_versions.setdefault(r[2], []).append(r[1])
                    if "RKMaster" in t and mcol:
                        for r in con.execute("SELECT modelId, uuid FROM RKMaster"):
                            if r[0] in master_versions:
                                master_uuid_versions[r[1]] = master_versions[r[0]]
                if "ZASSET" in t or "ZGENERICASSET" in t:
                    _photos5_terms(con, t, res)
                    continue
                _keywords(con, t, version_uuid, res)
                _places(con, t, version_uuid, res)
                _persons(con, t, version_uuid, master_versions, pending_faces, res)
        except (sqlite3.Error, OSError) as exc:
            res.notes.append(f"{os.path.relpath(path, root).replace(os.sep, "/")} illisible : {exc}")
    for muuid, name in pending_faces:
        for vu in master_uuid_versions.get(muuid, []):
            res.persons.append((vu, name))
    if pending_faces and not master_uuid_versions:
        res.notes.append("Visages trouvés mais impossibles à rattacher aux photos (table RKMaster absente).")
    for attr in ("keywords", "persons", "places"):
        setattr(res, attr, sorted(set(getattr(res, attr))))
    return res


def _photos5_terms(con, t, res) -> None:
    """Photos 5 et suivants : mots-clés et personnes nommées, rattachés à ZASSET.ZUUID."""
    import re
    asset = "ZASSET" if "ZASSET" in t else "ZGENERICASSET"
    ac0 = storage.columns(con, asset)
    skip = " OR ".join(f"COALESCE({c}, 0) != 0" for c in ("ZTRASHEDSTATE", "ZHIDDEN") if c in ac0)
    where = f" WHERE NOT ({skip})" if skip else ""
    # Photos à la corbeille ou masquées : absentes de l'index d'iphotor, leurs termes sont sans objet
    uuid_of = {r[0]: r[1] for r in con.execute(f"SELECT Z_PK, ZUUID FROM {asset}{where}") if r[1]}
    # Mots-clés : ZKEYWORD ← Z_<n>KEYWORDS (Z_<n>ASSETATTRIBUTES, Z_<m>KEYWORDS) → ZADDITIONALASSETATTRIBUTES.ZASSET
    if "ZKEYWORD" in t and "ZADDITIONALASSETATTRIBUTES" in t:
        kc = storage.columns(con, "ZKEYWORD")
        ac = storage.columns(con, "ZADDITIONALASSETATTRIBUTES")
        found = False
        for name in sorted(x for x in t if re.fullmatch(r"Z_\d+KEYWORDS", x)):
            cols = storage.columns(con, name)
            attr = next((c for c in sorted(cols) if re.fullmatch(r"Z_\d+ASSETATTRIBUTES", c)), None)
            kw = next((c for c in sorted(cols) if re.fullmatch(r"Z_\d+KEYWORDS", c)), None)
            if not attr or not kw or "ZTITLE" not in kc or "ZASSET" not in ac:
                continue
            found = True
            names = {r[0]: r[1] for r in con.execute("SELECT Z_PK, ZTITLE FROM ZKEYWORD") if r[1]}
            asset_of = {r[0]: r[1] for r in con.execute("SELECT Z_PK, ZASSET FROM ZADDITIONALASSETATTRIBUTES")}
            for r in con.execute(f"SELECT {attr}, {kw} FROM {name}"):
                u, n = uuid_of.get(asset_of.get(r[0])), names.get(r[1])
                if u and n:
                    res.keywords.append((u, str(n)))
            break
        if not found:
            res.notes.append("Photos.sqlite : table des mots-clés non reconnue, mots-clés ignorés.")
    # Personnes : ZPERSON (nom) ← ZDETECTEDFACE (ZPERSON|ZPERSONFORFACE, ZASSET|ZASSETFORFACE)
    if {"ZPERSON", "ZDETECTEDFACE"} <= t:
        pc = storage.columns(con, "ZPERSON")
        fc = storage.columns(con, "ZDETECTEDFACE")
        names_cols = [c for c in ("ZFULLNAME", "ZDISPLAYNAME") if c in pc]
        pcol, acol = _first(fc, "ZPERSONFORFACE", "ZPERSON"), _first(fc, "ZASSETFORFACE", "ZASSET")
        if names_cols and pcol and acol:
            names = {}
            for r in con.execute(f"SELECT Z_PK, {', '.join(names_cols)} FROM ZPERSON"):
                n = next((v for v in r[1:] if v and str(v).strip()), None)
                if n:
                    names[r[0]] = str(n).strip()
            for r in con.execute(f"SELECT {pcol}, {acol} FROM ZDETECTEDFACE WHERE {pcol} IS NOT NULL"):
                u, n = uuid_of.get(r[1]), names.get(r[0])
                if u and n:
                    res.persons.append((u, n))
        else:
            res.notes.append("Photos.sqlite : colonnes des visages non reconnues, personnes ignorées.")
    _photos5_places(con, t, uuid_of, res)


def unarchive(blob: bytes):
    """Décode une archive NSKeyedArchiver (plist binaire) en dict / list / valeurs Python.

    Les objets deviennent des dict (clé « $class » = nom de classe) ; NSArray/NSSet → list,
    NSDictionary → dict, NSString/NSMutableString → str. Aucune classe n'est instanciée.
    """
    import plistlib
    data = plistlib.loads(bytes(blob))
    if not isinstance(data, dict) or "$objects" not in data:
        return data
    objs = data["$objects"]
    memo: dict[int, object] = {}

    def res(v, depth=0):
        if isinstance(v, plistlib.UID):
            i = v.data
            if i in memo:
                return memo[i]
            if depth > 40 or not 0 <= i < len(objs):
                return None
            o = objs[i]
            if o == "$null":
                memo[i] = None
                return None
            if not isinstance(o, dict):
                memo[i] = o
                return o
            cls = objs[o["$class"].data].get("$classname", "") if isinstance(o.get("$class"), plistlib.UID) \
                and isinstance(objs[o["$class"].data], dict) else ""
            if "NS.string" in o:
                out = o["NS.string"]
            elif "NS.keys" in o and "NS.objects" in o:
                out = {}
                memo[i] = out
                for k, x in zip(o["NS.keys"], o["NS.objects"]):
                    out[str(res(k, depth + 1))] = res(x, depth + 1)
                return out
            elif "NS.objects" in o:
                out = []
                memo[i] = out
                out.extend(res(x, depth + 1) for x in o["NS.objects"])
                return out
            else:
                out = {"$class": cls}
                memo[i] = out
                for k, x in o.items():
                    if k != "$class":
                        out[k] = res(x, depth + 1)
                return out
            memo[i] = out
            return out
        if isinstance(v, list):
            return [res(x, depth + 1) for x in v]
        return v

    top = data.get("$top", {})
    return res(top.get("root", next(iter(top.values()), None)))


def place_label(info) -> str:
    """Libellé « ville, région, pays » d'une fiche de géocodage inverse de Photos (PLRevGeoLocationInfo)."""
    if not isinstance(info, dict):
        return ""
    parts: list[str] = []

    def add(v):
        v = str(v).strip() if v else ""
        if v and v.lower() not in (p.lower() for p in parts):
            parts.append(v)

    pa = info.get("postalAddress")
    if isinstance(pa, dict):
        for k in ("_city", "_state", "_country"):
            add(pa.get(k) or pa.get(k.lstrip("_")))
    if not parts:          # à défaut d'adresse postale : lieux du « mapItem », du plus précis au plus large
        mi = info.get("mapItem")
        infos = mi.get("sortedPlaceInfos") if isinstance(mi, dict) else None
        if isinstance(infos, list):
            names = [x.get("name") for x in infos if isinstance(x, dict) and x.get("name")]
            for n in (names[:1] + names[-1:]):
                add(n)
    return ", ".join(parts)


def _photos5_places(con, t, uuid_of, res) -> None:
    """Lieux : ZADDITIONALASSETATTRIBUTES.ZREVERSELOCATIONDATA (géocodage inverse calculé par Photos)."""
    if "ZADDITIONALASSETATTRIBUTES" not in t:
        return
    ac = storage.columns(con, "ZADDITIONALASSETATTRIBUTES")
    if "ZREVERSELOCATIONDATA" not in ac or "ZASSET" not in ac:
        res.notes.append("Photos.sqlite : pas de données de lieux (ZREVERSELOCATIONDATA).")
        return
    valid = " AND COALESCE(ZREVERSELOCATIONDATAISVALID, 1) != 0" if "ZREVERSELOCATIONDATAISVALID" in ac else ""
    bad = 0
    for asset_pk, blob in con.execute("SELECT ZASSET, ZREVERSELOCATIONDATA FROM ZADDITIONALASSETATTRIBUTES "
                                      f"WHERE ZREVERSELOCATIONDATA IS NOT NULL{valid}"):
        u = uuid_of.get(asset_pk)
        if not u:
            continue
        try:
            label = place_label(unarchive(blob))
        except Exception:          # archive illisible ou d'un format inattendu : ignorée
            label = ""
        if label:
            res.places.append((u, label))
        else:
            bad += 1
    if bad:
        res.notes.append(f"{bad} fiche(s) de lieu Photos illisible(s) ou sans nom, ignorée(s).")


def _keywords(con, t, version_uuid, res) -> None:
    if not {"RKKeyword", "RKKeywordForVersion"} <= t:
        return
    kc = storage.columns(con, "RKKeywordForVersion")
    vcol, kcol = _first(kc, "versionId"), _first(kc, "keywordId")
    if not vcol or not kcol:
        res.notes.append("RKKeywordForVersion : colonnes inattendues, mots-clés ignorés.")
        return
    names = {r[0]: r[1] for r in con.execute("SELECT modelId, name FROM RKKeyword") if r[1]}
    for r in con.execute(f"SELECT {vcol}, {kcol} FROM RKKeywordForVersion"):
        u, n = version_uuid.get(r[0]), names.get(r[1])
        if u and n:
            res.keywords.append((u, str(n)))


def _places(con, t, version_uuid, res) -> None:
    if "RKPlace" not in t:
        return
    pc = storage.columns(con, "RKPlace")
    ncol = _first(pc, "defaultName", "name", "displayName")
    if not ncol:
        return
    names = {r[0]: r[1] for r in con.execute(f"SELECT modelId, {ncol} FROM RKPlace") if r[1]}
    if "RKPlaceForVersion" in t:
        fc = storage.columns(con, "RKPlaceForVersion")
        vcol, pcol = _first(fc, "versionId"), _first(fc, "placeId")
        if vcol and pcol:
            for r in con.execute(f"SELECT {vcol}, {pcol} FROM RKPlaceForVersion"):
                u, n = version_uuid.get(r[0]), names.get(r[1])
                if u and n:
                    res.places.append((u, str(n)))
            return
    if "RKVersion" in t:
        vc = storage.columns(con, "RKVersion")
        pcol = _first(vc, "mainPlaceId", "placeId")
        if pcol:
            for r in con.execute(f"SELECT uuid, {pcol} FROM RKVersion WHERE {pcol} IS NOT NULL"):
                n = names.get(r[1])
                if n:
                    res.places.append((r[0], str(n)))


def _persons(con, t, version_uuid, master_versions, pending_faces, res) -> None:
    # Photos 1 à 4 : RKPerson (noms) + RKFace (personId, imageModelId = RKMaster ou RKVersion)
    if {"RKPerson", "RKFace"} <= t:
        pc = storage.columns(con, "RKPerson")
        ncol = _first(pc, "name", "displayName", "fullName")
        fc = storage.columns(con, "RKFace")
        pid = _first(fc, "personId")
        img = _first(fc, "imageModelId", "versionId", "masterId")
        if ncol and pid and img:
            names = {r[0]: r[1] for r in con.execute(f"SELECT modelId, {ncol} FROM RKPerson") if r[1]}
            for r in con.execute(f"SELECT {pid}, {img} FROM RKFace WHERE {pid} IS NOT NULL"):
                n = names.get(r[0])
                if not n:
                    continue
                if img == "versionId":
                    targets = [version_uuid.get(r[1])]
                else:     # imageModelId / masterId : identifiant de l'original
                    targets = master_versions.get(r[1]) or [version_uuid.get(r[1])]
                for u in targets:
                    if u:
                        res.persons.append((u, str(n)))
        return
    # iPhoto : Faces.db (RKDetectedFace masterUuid/faceKey + RKFaceName faceKey/name)
    if {"RKFaceName", "RKDetectedFace"} <= t:
        nc = storage.columns(con, "RKFaceName")
        dc = storage.columns(con, "RKDetectedFace")
        fk_n, name_c = _first(nc, "faceKey"), _first(nc, "name", "fullName")
        fk_d, mu = _first(dc, "faceKey"), _first(dc, "masterUuid")
        if fk_n and name_c and fk_d and mu:
            names = {r[0]: r[1] for r in con.execute(f"SELECT {fk_n}, {name_c} FROM RKFaceName") if r[1]}
            for r in con.execute(f"SELECT {mu}, {fk_d} FROM RKDetectedFace"):
                n = names.get(r[1])
                if n and r[0]:
                    pending_faces.append((r[0], str(n)))
