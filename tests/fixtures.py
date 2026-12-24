"""Données de test : photothèque iPhoto de démonstration (images synthétiques) et dossier d'images.

Aucune photo réelle : tout est généré. Usage en ligne de commande : python3 fixtures.py <dossier>.
build_demo(dossier) renvoie (chemin de la bibliothèque, chemin du dossier d'images).
"""
import datetime as dt
import math
import os
import plistlib
import random
import shutil
import sys

from PIL import Image, ImageDraw, ImageFilter

APPLE = dt.datetime(2001, 1, 1)

PALETTES = [  # ciel haut, ciel bas, collines, soleil
    ((40, 90, 170), (250, 180, 120), (40, 70, 60), (255, 230, 170)),
    ((20, 30, 70), (200, 90, 110), (30, 30, 50), (255, 200, 140)),
    ((110, 170, 230), (210, 235, 250), (70, 130, 80), (255, 255, 230)),
    ((70, 120, 160), (180, 210, 220), (90, 110, 130), (250, 250, 250)),
    ((240, 150, 90), (250, 220, 150), (120, 70, 50), (255, 240, 200)),
    ((60, 40, 110), (240, 120, 90), (50, 40, 70), (255, 210, 120)),
    ((140, 200, 220), (230, 245, 240), (40, 110, 120), (255, 255, 240)),
]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def scene(w, h, k):
    pal = PALETTES[k % len(PALETTES)]
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=lerp(pal[0], pal[1], y / h))
    sx, sy = random.randint(w // 5, 4 * w // 5), random.randint(h // 6, h // 2)
    r = random.randint(h // 14, h // 7)
    d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=pal[3])
    for layer in range(3):
        base = h * (0.55 + 0.13 * layer)
        amp = h * random.uniform(0.04, 0.12)
        ph = random.uniform(0, 6)
        fr = random.uniform(1.5, 4)
        pts = [(0, h)] + [(x, base - amp * math.sin(ph + fr * x / w * math.pi)) for x in range(0, w + 8, 8)] + [(w, h)]
        col = lerp(pal[2], (10, 15, 20), layer * 0.3)
        d.polygon(pts, fill=col)
    return img.filter(ImageFilter.GaussianBlur(1))


def exif_for(i, when, gps=None):
    ex = Image.Exif()
    ex[0x010F] = ["Canon", "Nikon", "FUJIFILM", "SONY"][i % 4]
    ex[0x0110] = ["Canon EOS 450D", "NIKON D7000", "X-T20", "ILCE-6000"][i % 4]
    ex[0x0132] = when.strftime("%Y:%m:%d %H:%M:%S")
    sub = ex.get_ifd(0x8769)
    sub[0x9003] = when.strftime("%Y:%m:%d %H:%M:%S")
    sub[0x829A] = (1, [60, 125, 250, 500][i % 4])
    sub[0x829D] = ([28, 40, 56, 80][i % 4], 10)
    sub[0x8827] = [100, 200, 400, 800][i % 4]
    sub[0x920A] = ([18, 35, 50, 85][i % 4], 1)
    # V4 : objectif, fabricant d'objectif, flash et programme d'exposition (explorateur EXIF) ;
    # une photo sur cinq garde des EXIF incomplets (ni objectif, ni flash, ni programme).
    if i % 5 != 4:
        sub[0xA434] = ["EF-S18-55mm f/3.5-5.6", "AF-S DX 35mm f/1.8G", "XF35mmF2 R WR", "E 50mm F1.8 OSS"][i % 4]
        sub[0xA433] = ["Canon", "Nikon", "FUJIFILM", "Sony"][i % 4]
        sub[0x9209] = 0x19 if i % 6 == 0 else 0x10        # déclenché (bit 0) ou non
        sub[0x8822] = [2, 3, 1, 4][i % 4]
    if gps:
        g = ex.get_ifd(0x8825)

        def dms(v):
            v = abs(v)
            d = int(v)
            m = int((v - d) * 60)
            return (float(d), float(m), round(((v - d) * 60 - m) * 60, 2))
        g[1], g[2] = ("N" if gps[0] >= 0 else "S"), dms(gps[0])
        g[3], g[4] = ("E" if gps[1] >= 0 else "W"), dms(gps[1])
    return ex


def tl(d):
    return (d - APPLE).total_seconds()


GPS_SPOTS = [(45.8992, 6.1294), (45.9237, 6.8694), (43.2965, 5.3698), (48.8584, 2.2945)]


def build_demo(out: str) -> tuple:
    random.seed(7)
    out = os.path.abspath(out)
    LIB = os.path.join(out, "iPhoto Library")
    FOLDER = os.path.join(out, "Images exemple")
    os.makedirs(os.path.join(LIB, "Masters"), exist_ok=True)
    events = [
        ("Week-end à la montagne", dt.datetime(2009, 2, 14, 10), 18),
        ("Bord de mer", dt.datetime(2009, 7, 22, 16), 24),
        ("Randonnée d'automne", dt.datetime(2010, 10, 3, 9), 20),
        ("Jardin au printemps", dt.datetime(2011, 4, 18, 14), 16),
        ("Vacances d'été", dt.datetime(2011, 8, 5, 11), 34),
        ("Coucher de soleil", dt.datetime(2012, 6, 30, 21), 14),
        ("Lac et forêt", dt.datetime(2012, 9, 9, 15), 22),
    ]
    master, rolls, pid = {}, [], 1
    captions = ["Vue depuis le col", "Matin calme", "Le vieux phare", "Sentier", "Reflets", "Fin de journée"]
    for rid, (name, start, n) in enumerate(events, start=1):
        keys = []
        for j in range(n):
            when = start + dt.timedelta(minutes=17 * j)
            rel = f"Masters/{when:%Y/%m/%d}/IMG_{1000 + pid:04d}.JPG"
            path = os.path.join(LIB, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            portrait = pid % 7 == 3
            w, h = (800, 1200) if portrait else (1200, 800)
            kind = "Image"
            if pid == 12:      # vidéo sans aperçu
                rel = rel.replace(".JPG", ".MOV")
                kind = "Movie"
            elif pid == 27:    # fichier manquant
                pass
            elif pid == 33:    # fichier illisible
                with open(path, "wb") as fh:
                    fh.write(b"not a jpeg")
            else:
                gps = GPS_SPOTS[(pid // 3) % len(GPS_SPOTS)] if pid % 3 == 0 else None
                if gps:
                    gps = (gps[0] + (pid % 7) * 0.002, gps[1] + (pid % 5) * 0.002)
                scene(w, h, pid).save(path, "JPEG", quality=82, exif=exif_for(pid, when, gps))
            master[str(pid)] = {
                "GUID": f"DEMO{pid:05d}", "MediaType": kind,
                "Caption": captions[pid % len(captions)] if pid % 5 == 0 else f"IMG_{1000 + pid:04d}",
                "Comment": "Photo de démonstration générée" if pid % 9 == 0 else "",
                "Rating": (pid % 6) if pid % 4 == 0 else 0, "Roll": rid,
                "ImagePath": os.path.join(LIB, rel), "OriginalPath": "",
                "DateAsTimerInterval": tl(when), "ModDateAsTimerInterval": tl(when),
            }
            keys.append(str(pid))
            pid += 1
        rolls.append({"RollID": rid, "RollName": name, "RollDateAsTimerInterval": tl(start),
                      "KeyList": keys, "ProjectUuid": f"ROLL{rid}"})
    allk = list(master)
    albums = [
        {"AlbumId": 1, "AlbumName": "Photos", "Album Type": "Master", "KeyList": allk, "GUID": "A1"},
        {"AlbumId": 10, "AlbumName": "Voyages", "Album Type": "Folder", "KeyList": [], "GUID": "A10"},
        {"AlbumId": 11, "AlbumName": "Montagne", "Album Type": "Regular", "Parent": 10,
         "KeyList": allk[0:18] + allk[58:70], "GUID": "A11"},
        {"AlbumId": 12, "AlbumName": "Littoral", "Album Type": "Regular", "Parent": 10,
         "KeyList": allk[18:42], "GUID": "A12"},
        {"AlbumId": 20, "AlbumName": "Sélection", "Album Type": "Regular", "KeyList": allk[::6], "GUID": "A20"},
        {"AlbumId": 21, "AlbumName": "Paysages panoramiques", "Album Type": "Regular",
         "KeyList": allk[5:40:3], "GUID": "A21"},
        {"AlbumId": 22, "AlbumName": "Les mieux notées", "Album Type": "Smart",
         "KeyList": [k for k in allk if master[k]["Rating"] >= 4], "GUID": "A22"},
        {"AlbumId": 23, "AlbumName": "Album vide", "Album Type": "Regular", "KeyList": [], "GUID": "A23"},
    ]
    for r in rolls:
        albums.append({"AlbumId": 100 + r["RollID"], "AlbumName": r["RollName"], "Album Type": "Event",
                       "GUID": r["ProjectUuid"], "KeyList": r["KeyList"]})
    with open(os.path.join(LIB, "AlbumData.xml"), "wb") as fh:
        plistlib.dump({"Archive Path": LIB, "Application Version": "9.6.1", "Master Image List": master,
                       "List of Rolls": rolls, "List of Albums": albums}, fh)

    for sub, n in (("", 9), ("Randonnées", 14), ("Randonnées/Alpes", 8), ("Famille", 11)):
        d = os.path.join(FOLDER, sub)
        os.makedirs(d, exist_ok=True)
        for j in range(n):
            scene(1000, 700, random.randint(0, 50)).save(os.path.join(d, f"photo_{j + 1:02d}.jpg"), quality=80,
                                                         exif=exif_for(j, dt.datetime(2020, 5, 1 + j % 28, 12)))
    # doublons pour les tests : copie exacte et version réduite d'une même image
    src = os.path.join(FOLDER, "photo_01.jpg")
    shutil.copyfile(src, os.path.join(FOLDER, "photo_01_copie.jpg"))
    with Image.open(src) as im:
        im.resize((500, 350)).save(os.path.join(FOLDER, "photo_01_reduite.jpg"), quality=70)
    return LIB, FOLDER


if __name__ == "__main__":
    lib, folder = build_demo(sys.argv[1])
    print(lib)
    print(folder)


def build_photos5(out: str, n: int = 24) -> str:
    """Bibliothèque Photos 5+ synthétique (schéma Core Data de macOS 11 : ZASSET, Z_28ASSETS…)."""
    import sqlite3
    lib = os.path.join(os.path.abspath(out), "Photos Library.photoslibrary")
    os.makedirs(os.path.join(lib, "database"), exist_ok=True)
    con = sqlite3.connect(os.path.join(lib, "database", "Photos.sqlite"))
    con.executescript("""
        CREATE TABLE ZASSET (Z_PK INTEGER PRIMARY KEY, ZUUID TEXT, ZDIRECTORY TEXT, ZFILENAME TEXT,
            ZDATECREATED REAL, ZMODIFICATIONDATE REAL, ZFAVORITE INTEGER, ZTRASHEDSTATE INTEGER, ZHIDDEN INTEGER,
            ZKIND INTEGER, ZMOMENT INTEGER, ZHASADJUSTMENTS INTEGER, ZWIDTH INTEGER, ZHEIGHT INTEGER);
        CREATE TABLE ZADDITIONALASSETATTRIBUTES (Z_PK INTEGER PRIMARY KEY, ZASSET INTEGER, ZTITLE TEXT,
            ZORIGINALFILENAME TEXT);
        CREATE TABLE ZGENERICALBUM (Z_PK INTEGER PRIMARY KEY, ZTITLE TEXT, ZKIND INTEGER, ZPARENTFOLDER INTEGER,
            ZTRASHEDSTATE INTEGER, ZUUID TEXT);
        CREATE TABLE Z_28ASSETS (Z_28ALBUMS INTEGER, Z_3ASSETS INTEGER, Z_FOK_3ASSETS INTEGER);
        CREATE TABLE ZMOMENT (Z_PK INTEGER PRIMARY KEY, ZUUID TEXT, ZTITLE TEXT, ZSTARTDATE REAL);
        INSERT INTO ZGENERICALBUM VALUES (1, NULL, 3999, NULL, 0, 'ROOT');
        INSERT INTO ZGENERICALBUM VALUES (2, 'Voyages', 4000, 1, 0, 'F1');
        INSERT INTO ZGENERICALBUM VALUES (3, 'Italie', 2, 2, 0, 'A1');
        INSERT INTO ZGENERICALBUM VALUES (4, 'Portraits', 2, 1, 0, 'A2');
        INSERT INTO ZGENERICALBUM VALUES (5, 'Supprimé', 2, 1, 1, 'A3');
        INSERT INTO ZMOMENT VALUES (1, 'M1', 'Rome', 600000000);
        INSERT INTO ZMOMENT VALUES (2, 'M2', NULL, 620000000);
    """)
    for i in range(1, n + 1):
        uuid = f"{i:08X}-0000-0000-0000-000000000000"
        d = "ABCDEF0123456789"[i % 16]
        name = f"{uuid}.jpeg"
        path = os.path.join(lib, "originals", d, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        scene(800, 600, i).save(path, "JPEG", quality=80)
        if i % 4 == 0:      # miniature dérivée (comme Photos)
            dp = os.path.join(lib, "resources", "derivatives", d, f"{uuid}_1_105_c.jpeg")
            os.makedirs(os.path.dirname(dp), exist_ok=True)
            scene(800, 600, i).resize((200, 150)).save(dp, quality=70)
        trashed = 1 if i == n else 0
        con.execute("INSERT INTO ZASSET VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (i, uuid, d, name, 600000000 + i * 3600, 600000000 + i * 3600, 1 if i % 5 == 0 else 0,
                     trashed, 0, 0, 1 if i <= 10 else 2, 0, 800, 600))
        con.execute("INSERT INTO ZADDITIONALASSETATTRIBUTES VALUES (?,?,?,?)",
                    (i, i, "Colisée" if i == 3 else None, f"IMG_{4000 + i}.JPG"))
    for pos, i in enumerate((2, 3, 4, 5)):
        con.execute("INSERT INTO Z_28ASSETS VALUES (3, ?, ?)", (i, pos))
    for pos, i in enumerate((7, 8)):
        con.execute("INSERT INTO Z_28ASSETS VALUES (4, ?, ?)", (i, pos))
    con.commit()
    con.close()
    return lib


# Variantes de schéma par version de Photos. Les numéros des tables de jointure Core Data changent
# d'une version à l'autre ; ceux d'ici sont VOLONTAIREMENT différents pour éprouver la détection,
# sans prétendre reproduire exactement chaque base d'Apple.
PHOTOS_SCHEMAS = {
    5: dict(model=13703, asset="ZGENERICASSET", join=(26, 34), kw=(1, 37), face=("ZPERSON", "ZASSET"), share=False),
    6: dict(model=14402, asset="ZASSET", join=(26, 3), kw=(1, 36), face=("ZPERSON", "ZASSET"), share=False),
    7: dict(model=15331, asset="ZASSET", join=(27, 3), kw=(1, 38), face=("ZPERSON", "ZASSET"), share=False),
    8: dict(model=16320, asset="ZASSET", join=(28, 3), kw=(1, 40), face=("ZPERSONFORFACE", "ZASSETFORFACE"),
            share=True),
    9: dict(model=17120, asset="ZASSET", join=(30, 3), kw=(1, 41), face=("ZPERSONFORFACE", "ZASSETFORFACE"),
            share=True),
    10: dict(model=18200, asset="ZASSET", join=(31, 3), kw=(1, 42), face=("ZPERSONFORFACE", "ZASSETFORFACE"),
             share=True),
}


def keyed_archive(root) -> bytes:
    """Archive NSKeyedArchiver minimale (plist binaire) : dict avec « $class » → objet, list → NSArray."""
    objs: list = ["$null"]
    classes: dict = {}

    def cls(name):
        if name not in classes:
            objs.append({"$classname": name, "$classes": [name, "NSObject"]})
            classes[name] = plistlib.UID(len(objs) - 1)
        return classes[name]

    def enc(v):
        if v is None:
            return plistlib.UID(0)
        i = len(objs)
        objs.append(None)
        if isinstance(v, dict):
            o = {k: enc(x) for k, x in v.items() if k != "$class"}
            o["$class"] = cls(v.get("$class", "NSObject"))
        elif isinstance(v, list):
            o = {"NS.objects": [enc(x) for x in v], "$class": cls("NSArray")}
        else:
            o = v
        objs[i] = o
        return plistlib.UID(i)

    top = enc(root)
    return plistlib.dumps({"$version": 100000, "$archiver": "NSKeyedArchiver", "$top": {"root": top},
                           "$objects": objs}, fmt=plistlib.FMT_BINARY)


def revgeo(city=None, state=None, country=None, places=None) -> bytes:
    """Fiche de géocodage inverse de Photos (PLRevGeoLocationInfo) synthétique."""
    info = {"$class": "PLRevGeoLocationInfo", "version": 13, "isHome": False, "countryCode": "FR"}
    if city or country:
        info["postalAddress"] = {"$class": "CNPostalAddress", "_city": city, "_state": state, "_country": country,
                                 "_street": "1 rue Exemple", "_ISOCountryCode": "fr"}
    if places:
        info["mapItem"] = {"$class": "PLRevGeoMapItem", "sortedPlaceInfos": [
            {"$class": "PLRevGeoMapItemAdditionalPlaceInfo", "name": n, "placeType": t, "area": 1.0}
            for n, t in places]}
    return keyed_archive(info)


def build_photos_version(out: str, version: int, n: int = 20) -> str:
    """Bibliothèque Photos <version> synthétique avec les cas particuliers :
    n°1 masquée, n°2 corbeille, n°3 original seulement dans iCloud (aperçu local), n°4 iCloud sans aperçu,
    n°5 retouchée (rendu), n°6–7 photothèque partagée (Photos 8+), n°8 vidéo ; mots-clés, personnes,
    description, album dans un dossier, album intelligent (ignoré), version lue dans Z_METADATA."""
    import sqlite3
    sc = PHOTOS_SCHEMAS[version]
    A = sc["asset"]
    ja, jb = sc["join"]
    ka, kb = sc["kw"]
    fp, fa = sc["face"]
    lib = os.path.join(os.path.abspath(out), f"Photos {version}.photoslibrary")
    os.makedirs(os.path.join(lib, "database"), exist_ok=True)
    con = sqlite3.connect(os.path.join(lib, "database", "Photos.sqlite"))
    share_cols = ", ZLIBRARYSCOPESHARESTATE INTEGER" if sc["share"] else ""
    con.executescript(f"""
        CREATE TABLE Z_METADATA (Z_VERSION INTEGER PRIMARY KEY, Z_UUID VARCHAR(255), Z_PLIST BLOB);
        CREATE TABLE {A} (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, ZUUID TEXT, ZDIRECTORY TEXT, ZFILENAME TEXT,
            ZDATECREATED REAL, ZMODIFICATIONDATE REAL, ZFAVORITE INTEGER, ZTRASHEDSTATE INTEGER, ZHIDDEN INTEGER,
            ZKIND INTEGER, ZMOMENT INTEGER, ZHASADJUSTMENTS INTEGER, ZLATITUDE REAL, ZLONGITUDE REAL{share_cols});
        CREATE TABLE ZADDITIONALASSETATTRIBUTES (Z_PK INTEGER PRIMARY KEY, ZASSET INTEGER, ZTITLE TEXT,
            ZORIGINALFILENAME TEXT, ZASSETDESCRIPTION INTEGER, ZREVERSELOCATIONDATA BLOB,
            ZREVERSELOCATIONDATAISVALID INTEGER);
        CREATE TABLE ZASSETDESCRIPTION (Z_PK INTEGER PRIMARY KEY, ZASSETATTRIBUTES INTEGER, ZLONGDESCRIPTION TEXT);
        CREATE TABLE ZGENERICALBUM (Z_PK INTEGER PRIMARY KEY, ZTITLE TEXT, ZKIND INTEGER, ZPARENTFOLDER INTEGER,
            ZTRASHEDSTATE INTEGER, ZUUID TEXT);
        CREATE TABLE Z_{ja}ASSETS (Z_{ja}ALBUMS INTEGER, Z_{jb}ASSETS INTEGER, Z_FOK_{jb}ASSETS INTEGER);
        CREATE TABLE ZMOMENT (Z_PK INTEGER PRIMARY KEY, ZUUID TEXT, ZTITLE TEXT, ZSTARTDATE REAL);
        CREATE TABLE ZKEYWORD (Z_PK INTEGER PRIMARY KEY, ZTITLE TEXT);
        CREATE TABLE Z_{ka}KEYWORDS (Z_{ka}ASSETATTRIBUTES INTEGER, Z_{kb}KEYWORDS INTEGER);
        CREATE TABLE ZPERSON (Z_PK INTEGER PRIMARY KEY, ZFULLNAME TEXT, ZDISPLAYNAME TEXT);
        CREATE TABLE ZDETECTEDFACE (Z_PK INTEGER PRIMARY KEY, {fp} INTEGER, {fa} INTEGER);
        INSERT INTO ZGENERICALBUM VALUES (1, NULL, 3999, NULL, 0, 'ROOT');
        INSERT INTO ZGENERICALBUM VALUES (2, 'Famille', 4000, 1, 0, 'F1');
        INSERT INTO ZGENERICALBUM VALUES (3, 'Anniversaires', 2, 2, 0, 'A1');
        INSERT INTO ZGENERICALBUM VALUES (4, 'Récents (intelligent)', 1507, 1, 0, 'S1');
        INSERT INTO ZMOMENT VALUES (1, 'M1', 'Lyon', 700000000);
        INSERT INTO ZKEYWORD VALUES (1, 'Plage'), (2, 'Coucher de soleil');
        INSERT INTO ZPERSON VALUES (1, 'Alice Martin', 'Alice'), (2, NULL, 'Bruno'), (3, NULL, NULL);
    """)
    con.execute("INSERT INTO Z_METADATA VALUES (1, 'X', ?)",
                (plistlib.dumps({"PLModelVersion": sc["model"]}, fmt=plistlib.FMT_BINARY),))
    con.execute("INSERT INTO ZASSETDESCRIPTION VALUES (1, 9, 'Dîner sur la terrasse')")
    for i in range(1, n + 1):
        uuid = f"{version:02d}{i:06X}-AAAA-BBBB-CCCC-000000000000"
        d = "0123456789ABCDEF"[i % 16]
        video = i == 8
        name = f"{uuid}.{'mov' if video else 'jpeg'}"
        if i not in (3, 4):            # 3 et 4 : original resté dans iCloud
            path = os.path.join(lib, "originals", d, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if video:
                with open(path, "wb") as fh:
                    fh.write(b"\0\0\0\x18ftypqt  ")
            else:
                scene(640, 480, i + version).save(path, "JPEG", quality=80)
        if i in (3, 5, 8, 10):         # aperçus locaux
            dp = os.path.join(lib, "resources", "derivatives", d, f"{uuid}_1_105_c.jpeg")
            os.makedirs(os.path.dirname(dp), exist_ok=True)
            scene(640, 480, i + version).resize((320, 240)).save(dp, quality=75)
        if i == 5:                     # version retouchée
            rp = os.path.join(lib, "resources", "renders", d, f"{uuid}_1_201_a.jpeg")
            os.makedirs(os.path.dirname(rp), exist_ok=True)
            scene(640, 480, i + version).convert("L").convert("RGB").save(rp, quality=80)
        row = [i, 3, uuid, d, name, 700000000 + i * 600, 700000000 + i * 600, 1 if i in (9, 10) else 0,
               1 if i == 2 else 0, 1 if i == 1 else 0, 1 if video else 0, 1 if i <= 12 else None,
               1 if i == 5 else 0]
        # GPS tenu par Photos : n°3 (original dans iCloud), n°9, n°10 ; n°1 masquée ; −180 = aucune position
        row += {3: [45.7640, 4.8357], 9: [45.7597, 4.8422], 10: [43.2965, 5.3698], 1: [43.70, 7.26],
                11: [0.0, 0.0]}.get(i, [-180.0, -180.0])
        if sc["share"]:
            row.append(1 if i in (6, 7) else 0)
        con.execute(f"INSERT INTO {A} VALUES ({','.join('?' * len(row))})", row)
        geo, ok = {9: (revgeo("Lyon", "Auvergne-Rhône-Alpes", "France"), 1),       # adresse postale
                   10: (revgeo(places=[("Vieux Lyon", 6), ("Lyon", 4), ("France", 1)]), 1),  # mapItem seul
                   11: (revgeo("Paris", None, "France"), 0),                        # fiche marquée invalide
                   12: (b"pas une archive", 1),                                     # illisible
                   1: (revgeo("Nice", None, "France"), 1)}.get(i, (None, None))      # photo masquée
        con.execute("INSERT INTO ZADDITIONALASSETATTRIBUTES VALUES (?,?,?,?,?,?,?)",
                    (i, i, "Gâteau" if i == 9 else None, f"IMG_{7000 + i}.{'MOV' if video else 'HEIC'}",
                     1 if i == 9 else None, geo, ok))
    for pos, i in enumerate((9, 10, 11, 1, 2)):     # 1 masquée et 2 à la corbeille : écartées
        con.execute(f"INSERT INTO Z_{ja}ASSETS VALUES (3, ?, ?)", (i, pos))
    con.executemany(f"INSERT INTO Z_{ka}KEYWORDS VALUES (?, ?)", [(9, 1), (10, 1), (10, 2), (1, 2)])
    con.executemany(f"INSERT INTO ZDETECTEDFACE ({fp}, {fa}) VALUES (?, ?)",
                    [(1, 9), (2, 9), (1, 11), (3, 12), (None, 13)])
    con.commit()
    con.close()
    return lib
