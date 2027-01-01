"""Noms de lieux hors ligne (2.12) : ville, région, pays d'une position GPS, sans Tkinter.

Source : GeoNames (https://www.geonames.org, licence CC BY 4.0) — villes de plus de 1 000 habitants
(cities1000), régions (admin1CodesASCII) et pays (countryInfo). Les fichiers sont téléchargés UNE fois,
à la demande de l'utilisateur, puis réduits dans une petite base SQLite du cache d'iphotor. Ensuite,
toute recherche est locale : aucune coordonnée de photo n'est jamais envoyée.

Le lieu d'une position est la ville la plus proche (dans un rayon de MAX_KM), avec sa région et son pays.

V5 (étape 4) : ``Gazetteer.search`` cherche une ville par son nom, dans la même base locale, sans
connexion (« Annecy », « saint etienne », « Paris, France ») : décision de l'auteur du 29/12, à la
place d'une recherche d'adresse en ligne (la politique d'usage de Nominatim ne convient pas).

Après la 5.0.0 : la recherche trouve aussi une ville par ses **autres noms** (« Venise », « Londres », « Anvers »,
« Mayence »), tirés de la colonne ``alternatenames`` du même fichier cities1000 : aucun fichier de plus.
GeoNames n'y indique pas la langue ; seuls les noms en alphabet latin avec une majuscule sont gardés
(ni codes d'aéroport, ni translittérations en minuscules). Base version 2 (table ``alias``) ; une base
version 1 reste utilisable, sans ces noms, jusqu'à sa mise à jour.
"""

from __future__ import annotations

import io
import math
import os
import sqlite3
import re
import threading
import unicodedata
import urllib.request
import zipfile
from typing import Callable, Optional

BASE_URL = "https://download.geonames.org/export/dump/"
FILES = ("cities1000.zip", "admin1CodesASCII.txt", "countryInfo.txt")
DB_NAME = "lieux.sqlite3"
DB_VERSION = "2"
COMPATIBLE_VERSIONS = ("1", "2")     # la 1 n'a pas les autres noms (table alias)
ATTRIBUTION = "Noms de lieux : GeoNames (CC BY 4.0)"
DOWNLOAD_SIZE = "≈ 11 Mo"
MAX_KM = 40.0
STEP = 0.2                     # case de la grille de recherche, en degrés (≈ 22 km)

# Noms des pays en français (codes ISO 3166-1) ; à défaut, le nom anglais de GeoNames.
_FR = """AD Andorre;AE Émirats arabes unis;AF Afghanistan;AG Antigua-et-Barbuda;AI Anguilla;AL Albanie;AM Arménie;
AO Angola;AQ Antarctique;AR Argentine;AS Samoa américaines;AT Autriche;AU Australie;AW Aruba;AX Åland;AZ Azerbaïdjan;
BA Bosnie-Herzégovine;BB Barbade;BD Bangladesh;BE Belgique;BF Burkina Faso;BG Bulgarie;BH Bahreïn;BI Burundi;
BJ Bénin;BL Saint-Barthélemy;BM Bermudes;BN Brunei;BO Bolivie;BQ Pays-Bas caribéens;BR Brésil;BS Bahamas;
BT Bhoutan;BW Botswana;BY Biélorussie;BZ Belize;CA Canada;CC Îles Cocos;CD République démocratique du Congo;
CF République centrafricaine;CG Congo;CH Suisse;CI Côte d'Ivoire;CK Îles Cook;CL Chili;CM Cameroun;CN Chine;
CO Colombie;CR Costa Rica;CU Cuba;CV Cap-Vert;CW Curaçao;CX Île Christmas;CY Chypre;CZ Tchéquie;DE Allemagne;
DJ Djibouti;DK Danemark;DM Dominique;DO République dominicaine;DZ Algérie;EC Équateur;EE Estonie;EG Égypte;
EH Sahara occidental;ER Érythrée;ES Espagne;ET Éthiopie;FI Finlande;FJ Fidji;FK Îles Malouines;FM Micronésie;
FO Îles Féroé;FR France;GA Gabon;GB Royaume-Uni;GD Grenade;GE Géorgie;GF Guyane;GG Guernesey;GH Ghana;
GI Gibraltar;GL Groenland;GM Gambie;GN Guinée;GP Guadeloupe;GQ Guinée équatoriale;GR Grèce;GT Guatemala;GU Guam;
GW Guinée-Bissau;GY Guyana;HK Hong Kong;HN Honduras;HR Croatie;HT Haïti;HU Hongrie;ID Indonésie;IE Irlande;
IL Israël;IM Île de Man;IN Inde;IQ Irak;IR Iran;IS Islande;IT Italie;JE Jersey;JM Jamaïque;JO Jordanie;JP Japon;
KE Kenya;KG Kirghizistan;KH Cambodge;KI Kiribati;KM Comores;KN Saint-Christophe-et-Niévès;KP Corée du Nord;
KR Corée du Sud;KW Koweït;KY Îles Caïmans;KZ Kazakhstan;LA Laos;LB Liban;LC Sainte-Lucie;LI Liechtenstein;
LK Sri Lanka;LR Liberia;LS Lesotho;LT Lituanie;LU Luxembourg;LV Lettonie;LY Libye;MA Maroc;MC Monaco;MD Moldavie;
ME Monténégro;MF Saint-Martin;MG Madagascar;MH Îles Marshall;MK Macédoine du Nord;ML Mali;MM Birmanie;MN Mongolie;
MO Macao;MP Îles Mariannes du Nord;MQ Martinique;MR Mauritanie;MS Montserrat;MT Malte;MU Maurice;MV Maldives;
MW Malawi;MX Mexique;MY Malaisie;MZ Mozambique;NA Namibie;NC Nouvelle-Calédonie;NE Niger;NF Île Norfolk;NG Nigeria;
NI Nicaragua;NL Pays-Bas;NO Norvège;NP Népal;NR Nauru;NU Niue;NZ Nouvelle-Zélande;OM Oman;PA Panama;PE Pérou;
PF Polynésie française;PG Papouasie-Nouvelle-Guinée;PH Philippines;PK Pakistan;PL Pologne;PM Saint-Pierre-et-Miquelon;
PN Îles Pitcairn;PR Porto Rico;PS Palestine;PT Portugal;PW Palaos;PY Paraguay;QA Qatar;RE La Réunion;RO Roumanie;
RS Serbie;RU Russie;RW Rwanda;SA Arabie saoudite;SB Îles Salomon;SC Seychelles;SD Soudan;SE Suède;SG Singapour;
SH Sainte-Hélène;SI Slovénie;SJ Svalbard et Jan Mayen;SK Slovaquie;SL Sierra Leone;SM Saint-Marin;SN Sénégal;
SO Somalie;SR Suriname;SS Soudan du Sud;ST Sao Tomé-et-Principe;SV Salvador;SX Saint-Martin (Pays-Bas);SY Syrie;
SZ Eswatini;TC Îles Turques-et-Caïques;TD Tchad;TG Togo;TH Thaïlande;TJ Tadjikistan;TK Tokelau;TL Timor oriental;
TM Turkménistan;TN Tunisie;TO Tonga;TR Turquie;TT Trinité-et-Tobago;TV Tuvalu;TW Taïwan;TZ Tanzanie;UA Ukraine;
UG Ouganda;US États-Unis;UY Uruguay;UZ Ouzbékistan;VA Vatican;VC Saint-Vincent-et-les-Grenadines;VE Venezuela;
VG Îles Vierges britanniques;VI Îles Vierges des États-Unis;VN Viêt Nam;VU Vanuatu;WF Wallis-et-Futuna;WS Samoa;
XK Kosovo;YE Yémen;YT Mayotte;ZA Afrique du Sud;ZM Zambie;ZW Zimbabwe"""
COUNTRY_FR = dict(item.strip().split(" ", 1) for item in _FR.replace("\n", "").split(";") if item.strip())

SCHEMA = """
CREATE TABLE info (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE city (name TEXT, lat REAL, lon REAL, cc TEXT, a1 TEXT, pop INTEGER);
CREATE TABLE admin1 (code TEXT PRIMARY KEY, name TEXT);
CREATE TABLE country (cc TEXT PRIMARY KEY, name TEXT);
CREATE TABLE alias (city INTEGER, name TEXT, norm TEXT);
"""


def db_path(cache_dir: str) -> str:
    return os.path.join(cache_dir, DB_NAME)


def is_installed(cache_dir: str) -> bool:
    p = db_path(cache_dir)
    if not os.path.isfile(p):
        return False
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            r = con.execute("SELECT value FROM info WHERE key = 'version'").fetchone()
            return bool(r and r[0] in COMPATIBLE_VERSIONS)
        finally:
            con.close()
    except sqlite3.Error:
        return False


def has_aliases(cache_dir: str) -> bool:
    """Vrai si la base installée connaît les autres noms des villes (version 2)."""
    try:
        con = sqlite3.connect(f"file:{db_path(cache_dir)}?mode=ro", uri=True)
        try:
            r = con.execute("SELECT value FROM info WHERE key = 'version'").fetchone()
            return bool(r and r[0] == DB_VERSION)
        finally:
            con.close()
    except sqlite3.Error:
        return False


def _latin(text: str) -> bool:
    return all(ord(ch) < 0x250 or 0x1E00 <= ord(ch) <= 0x1EFF for ch in text)


def aliases(name: str, alternatenames: str) -> list[tuple[str, str]]:
    """Autres noms utiles d'une ville : [(nom, forme normalisée)], sans doublon ni le nom lui-même.
    Gardés : alphabet latin, au moins une majuscule (« Venise », « Aix-la-Chapelle ») ; écartés : codes
    d'aéroport (« MUC »), translittérations en minuscules (« lun dun »)."""
    own = normalize(name)
    found: dict = {}
    for a in str(alternatenames or "").split(","):
        a = a.strip()
        if len(a) < 2 or a == a.lower() or not _latin(a):
            continue
        if a.isupper() and len(a) <= 4:
            continue
        n = normalize(a)
        if len(n) < 2 or n == own:
            continue
        # même forme écrite deux fois (« Bale », « Bâle ») : garder celle qui a ses accents
        if n not in found or sum(not ch.isascii() for ch in a) > sum(not ch.isascii() for ch in found[n]):
            found[n] = a
    return [(a, n) for n, a in found.items()]


def install(cache_dir: str, user_agent: str, progress: Optional[Callable] = None,
            cancel: Optional[threading.Event] = None) -> int:
    """Télécharge les fichiers GeoNames et construit la base locale ; renvoie le nombre de villes."""
    os.makedirs(cache_dir, exist_ok=True)
    data = {}
    for k, name in enumerate(FILES):
        if cancel is not None and cancel.is_set():
            raise InterruptedError
        if progress:
            progress(k, len(FILES) + 1, f"Téléchargement de {name}…")
        req = urllib.request.Request(BASE_URL + name, headers={"User-Agent": user_agent})
        with urllib.request.urlopen(req, timeout=60) as resp:
            buf = io.BytesIO()
            while True:
                if cancel is not None and cancel.is_set():
                    raise InterruptedError
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                buf.write(chunk)
        data[name] = buf.getvalue()
    if progress:
        progress(len(FILES), len(FILES) + 1, "Préparation de la base des lieux…")
    tmp = db_path(cache_dir) + ".part"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    n = 0
    try:
        con.executescript(SCHEMA)
        with zipfile.ZipFile(io.BytesIO(data["cities1000.zip"])) as z:
            with z.open("cities1000.txt") as f:
                rows, alias_rows = [], []
                for raw in io.TextIOWrapper(f, encoding="utf-8"):
                    c = raw.rstrip("\n").split("\t")
                    if len(c) < 15:
                        continue
                    try:
                        row = (len(rows) + 1, c[1], float(c[4]), float(c[5]), c[8], c[10], int(c[14] or 0))
                    except ValueError:
                        continue
                    rows.append(row)
                    alias_rows.extend((row[0], a, norm) for a, norm in aliases(c[1], c[3]))
                con.executemany("INSERT INTO city (rowid, name, lat, lon, cc, a1, pop) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                rows)
                con.executemany("INSERT INTO alias VALUES (?, ?, ?)", alias_rows)
                n = len(rows)
        for line in data["admin1CodesASCII.txt"].decode("utf-8").splitlines():
            c = line.split("\t")
            if len(c) >= 2:
                con.execute("INSERT OR REPLACE INTO admin1 VALUES (?, ?)", (c[0], c[1]))
        for line in data["countryInfo.txt"].decode("utf-8").splitlines():
            if line.startswith("#"):
                continue
            c = line.split("\t")
            if len(c) >= 5:
                con.execute("INSERT OR REPLACE INTO country VALUES (?, ?)", (c[0], c[4]))
        con.execute("INSERT INTO info VALUES ('version', ?)", (DB_VERSION,))
        con.commit()
    finally:
        con.close()
    if n == 0:
        os.remove(tmp)
        raise ValueError("aucune ville lue dans le fichier GeoNames")
    os.replace(tmp, db_path(cache_dir))
    return n


def normalize(text: str) -> str:
    """Forme de comparaison : minuscules, sans accents, tirets et apostrophes en espaces, « st » → saint."""
    t = unicodedata.normalize("NFKD", str(text or "")).casefold()
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = re.sub(r"[-'’`.()/]+", " ", t)
    t = " ".join(t.split())
    t = re.sub(r"\bst\b", "saint", t)
    return re.sub(r"\bste\b", "sainte", t)


SEARCH_LIMIT = 30


class Gazetteer:
    """Recherche locale de la ville la plus proche (grille de cases de STEP degrés)."""

    def __init__(self, cache_dir: str):
        self.grid: dict = {}
        self.admin1: dict = {}
        self.country: dict = {}
        self.path = db_path(cache_dir)
        self.has_aliases = has_aliases(cache_dir)
        con = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
        try:
            for cid, name, lat, lon, cc, a1, pop in con.execute(
                    "SELECT rowid, name, lat, lon, cc, a1, pop FROM city"):
                key = (math.floor(lat / STEP), math.floor(lon / STEP))
                self.grid.setdefault(key, []).append((lat, lon, name, cc, a1, pop, cid))
            self.admin1 = dict(con.execute("SELECT code, name FROM admin1"))
            self.country = dict(con.execute("SELECT cc, name FROM country"))
        finally:
            con.close()
        self._cache: dict = {}

    def country_name(self, cc: str) -> str:
        return COUNTRY_FR.get(cc) or self.country.get(cc) or cc or "Pays inconnu"

    def region_name(self, cc: str, a1: str) -> str:
        return self.admin1.get(f"{cc}.{a1}") or "Région inconnue"

    def search(self, text: str, limit: int = SEARCH_LIMIT) -> list[dict]:
        """Villes dont le nom, ou l'un de leurs autres noms (base version 2), correspond à ``text``
        (hors ligne). « Ville, région ou pays » restreint la recherche. Ordre : nom exact, début du nom,
        début d'un mot, ailleurs ; puis population. Chaque résultat : {name, alias, region, country, lat,
        lon, pop} ; ``alias`` est l'autre nom trouvé (« Venise » pour Venice), None si c'est le nom."""
        parts = [normalize(x) for x in str(text or "").split(",")]
        q, filters = parts[0], [f for f in parts[1:] if f]
        if len(q) < 2:
            return []
        if getattr(self, "_names", None) is None:
            self._names = [(normalize(c[2]), c) for cell in self.grid.values() for c in cell]

        def rank_of(norm: str) -> int:
            if norm == q:
                return 0
            if norm.startswith(q):
                return 1
            return 2 if (" " + q) in (" " + norm) else 3

        def wanted(c) -> bool:
            if not filters:
                return True
            where = " ".join((normalize(self.region_name(c[3], c[4])), normalize(self.country_name(c[3])),
                              normalize(self.country.get(c[3], "")), c[3].casefold()))
            return all(f in where for f in filters)

        best: dict = {}                          # ville → (rang, 0 nom / 1 autre nom, forme, autre nom)
        for norm, c in self._names:
            if q in norm and wanted(c):
                best[c[6]] = (rank_of(norm), 0, norm, None, c)
        if self.has_aliases:
            if getattr(self, "_by_id", None) is None:
                self._by_id = {c[6]: c for cell in self.grid.values() for c in cell}
            con = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
            try:
                hits = con.execute("SELECT city, name, norm FROM alias WHERE instr(norm, ?) > 0", (q,)).fetchall()
            finally:
                con.close()
            for cid, alias, norm in hits:
                c = self._by_id.get(cid)
                if c is None or not wanted(c):
                    continue
                cand = (rank_of(norm), 1, norm, alias, c)
                if cid not in best or cand[:2] < best[cid][:2]:
                    best[cid] = cand
        found = sorted(best.values(), key=lambda x: (x[0], -x[4][5], x[1], x[2]))
        return [{"name": c[2], "alias": alias, "region": self.region_name(c[3], c[4]),
                 "country": self.country_name(c[3]), "lat": c[0], "lon": c[1], "pop": c[5]}
                for _r, _s, _n, alias, c in found[:limit]]

    def nearest(self, lat: float, lon: float, max_km: float = MAX_KM) -> Optional[tuple]:
        """(ville, région, pays) de la ville la plus proche, ou None au-delà de max_km."""
        ck = (round(lat, 3), round(lon, 3))
        if ck in self._cache:
            return self._cache[ck]
        i0, j0 = math.floor(lat / STEP), math.floor(lon / STEP)
        k = max(0.05, math.cos(math.radians(lat)))
        best, best_d = None, None
        rings = int(max_km / (STEP * 111.0 * k)) + 1
        for ring in range(0, min(rings, 6) + 1):
            for i in range(i0 - ring, i0 + ring + 1):
                for j in range(j0 - ring, j0 + ring + 1):
                    if max(abs(i - i0), abs(j - j0)) != ring:
                        continue
                    for c in self.grid.get((i, j), ()):
                        d = (c[0] - lat) ** 2 + ((c[1] - lon) * k) ** 2
                        if best_d is None or d < best_d:
                            best, best_d = c, d
            # au-delà de cet anneau, rien ne peut être plus proche que le meilleur trouvé
            if best is not None and math.sqrt(best_d) <= ring * STEP * k:
                break
        result = None
        if best is not None and math.sqrt(best_d) * 111.0 <= max_km:
            result = (best[2], self.region_name(best[3], best[4]), self.country_name(best[3]))
        self._cache[ck] = result
        return result
