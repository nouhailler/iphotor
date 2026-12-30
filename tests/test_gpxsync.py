"""5.0 — géolocalisation par un parcours GPX : calcul des positions (iphotorlib/gpxsync.py), sans interface.

    python3 tests/test_gpxsync.py

Parcours et JPEG générés. Heure d'été et d'hiver, fractions de seconde, décalage noté par l'appareil,
pauses et trous du parcours, nuits du changement d'heure, appareil en retard et conseil de décalage,
GPX 1.0 et itinéraires, antiméridien, fichiers piégés ou illisibles, essai ``--gpx`` en lecture seule.
"""
import datetime as dt
import os
import sys
import shutil
import subprocess
import tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from helpers import write_jpeg, make_exif, snapshot, diff  # noqa: E402
from iphotorlib import gpxsync as G  # noqa: E402

ok = fail = 0
def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1
        print("OK   ", name)
    else:
        fail += 1
        print("ÉCHEC", name, info)

tmp = tempfile.mkdtemp()
U = dt.timezone.utc
def iso(d, z="Z"): return d.strftime("%Y-%m-%dT%H:%M:%S") + z

def gpx(path, segs, ns="http://www.topografix.com/GPX/1/1", extra=""):
    out = [f'<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="essai" xmlns="{ns}">',
           "<trk><name>Randonnée d'essai</name>"]
    for seg in segs:
        out.append("<trkseg>")
        for (t, la, lo, el) in seg:
            out.append(f'<trkpt lat="{la}" lon="{lo}">' + (f"<ele>{el}</ele>" if el is not None else "")
                       + (f"<time>{t}</time>" if t else "") + "</trkpt>")
        out.append("</trkseg>")
    out.append("</trk>" + extra + "</gpx>")
    open(path, "w").write("\n".join(out))
    return path

# parcours d'été : 14/07/2026 08:00Z → 10:00Z, un point toutes les 10 s, lat 45 + k*1e-4, lon 6 + k*1e-4
start = dt.datetime(2026, 7, 14, 8, 0, tzinfo=U)
seg1 = [(iso(start + dt.timedelta(seconds=10 * k)), 45 + k * 1e-4, 6 + k * 1e-4, 1000 + k) for k in range(721)]
# second segment après une pause de 30 min : 10:30Z → 11:00Z
s2 = start + dt.timedelta(hours=2, minutes=30)
seg2 = [(iso(s2 + dt.timedelta(seconds=10 * k)), 46 + k * 1e-4, 7, None) for k in range(181)]
# trou de 10 min dans le segment 3 : 12:00Z → 12:10Z, puis 12:20Z → 12:30Z
s3 = start + dt.timedelta(hours=4)
seg3 = [(iso(s3 + dt.timedelta(seconds=60 * k)), 47, 8 + k * 1e-3, None) for k in range(11)] + \
       [(iso(s3 + dt.timedelta(minutes=20 + k)), 47.5, 8.5, None) for k in range(11)] + [(None, 1, 1, None)]
gp = gpx(os.path.join(tmp, "parcours.gpx"), [seg1, seg2, seg3])
tr = G.read_gpx(gp)
check("lecture : 3 segments, points sans heure ignorés", len(tr.segments) == 3 and tr.skipped == 1, (len(tr.segments), tr.skipped))
check("lecture : nom de la trace", tr.name == "Randonnée d'essai", tr.name)
check("lecture : altitude présente", tr.has_elevation)

ph = os.path.join(tmp, "photos")
def photo(name, local, **kw):
    ex = make_exif(when=local)
    sub = ex.get_ifd(0x8769)
    if "subsec" in kw:
        sub[0x9291] = kw["subsec"]
    if "offset" in kw:
        sub[0x9011] = kw["offset"]
    return write_jpeg(os.path.join(ph, name), exif=ex, seed=len(name))

# heure locale d'été = UTC + 2
p_interp = photo("a_interp.jpg", dt.datetime(2026, 7, 14, 10, 30, 5))          # 08:30:05Z → k=180,5
p_exact = photo("b_exact.jpg", dt.datetime(2026, 7, 14, 11, 0, 0))               # 09:00:00Z → k=360
p_subsec = photo("c_subsec.jpg", dt.datetime(2026, 7, 14, 10, 30, 5), subsec="5")  # 08:30:05,5Z
p_pause = photo("d_pause.jpg", dt.datetime(2026, 7, 14, 12, 15, 0))              # 10:15Z : entre segments, 15 min
p_pause_pres = photo("e_pause_proche.jpg", dt.datetime(2026, 7, 14, 12, 1, 0))   # 10:01Z : 60 s après la fin du seg1
p_trou = photo("f_trou.jpg", dt.datetime(2026, 7, 14, 14, 15, 0))                # 12:15Z : trou de 10 min, 5 min de chaque côté
p_trou_pres = photo("g_trou_proche.jpg", dt.datetime(2026, 7, 14, 14, 11, 30))   # 12:11:30Z : 90 s après 12:10
p_avant = photo("h_avant.jpg", dt.datetime(2026, 7, 14, 9, 59, 0))               # 07:59Z : 60 s avant le début
p_loin = photo("i_loin.jpg", dt.datetime(2026, 7, 14, 9, 0, 0))                  # 07:00Z : 1 h avant
p_off = photo("j_offset.jpg", dt.datetime(2026, 7, 14, 9, 30, 5), offset="+01:00")  # 08:30:05Z grâce à l'offset
p_nodate = write_jpeg(os.path.join(ph, "k_sans_date.jpg"), no_exif=True)
p_gps = write_jpeg(os.path.join(ph, "l_deja.jpg"), when=dt.datetime(2026, 7, 14, 10, 30, 5), gps=(43.5, 1.4))
from PIL import Image  # noqa: E402
Image.new("RGB", (40, 30)).save(os.path.join(ph, "m_image.png"), exif=make_exif(when=dt.datetime(2026, 7, 14, 10, 30, 5)))
os.makedirs(os.path.join(ph, ".cache"))
open(os.path.join(ph, ".iphotor-ecriture-x.jpg"), "wb").write(b"x")

before = snapshot(ph, tmp)
paths = G.photos_in(ph)
check("photos_in : cachés et temporaires ignorés, PNG compris", len(paths) == 13 and not any("/." in p for p in paths), len(paths))
props = {os.path.basename(p.path): p for p in G.propose(tr, paths)}
a = props["a_interp.jpg"]
check("interpolée en été (+2 h)", a.status == G.INTERPOLEE and abs(a.lat - (45 + 180.5e-4)) < 1e-9 and abs(a.lon - (6 + 180.5e-4)) < 1e-9, (a.status, a.lat, a.lon))
check("altitude interpolée", a.ele is not None and abs(a.ele - 1180.5) < 1e-6, a.ele)
check("écart = 5 s au point le plus proche", abs(a.gap - 5) < 1e-6, a.gap)
b = props["b_exact.jpg"]
check("point exact", b.status == G.INTERPOLEE and abs(b.lat - (45 + 360e-4)) < 1e-9 and b.gap == 0, (b.lat, b.gap))
c = props["c_subsec.jpg"]
check("fractions de seconde (SubSecTimeOriginal)", abs(c.lat - (45 + 180.55e-4)) < 1e-9, c.lat)
check("pause entre deux segments : hors parcours, pas d'interpolation", props["d_pause.jpg"].status == G.HORS, props["d_pause.jpg"].status)
e = props["e_pause_proche.jpg"]
check("60 s après la fin d'un segment : point le plus proche (fin du segment)", e.status == G.PROCHE and abs(e.lat - (45 + 720e-4)) < 1e-9, (e.status, e.lat))
check("trou de 10 min dans un segment : hors parcours", props["f_trou.jpg"].status == G.HORS, props["f_trou.jpg"].status)
g = props["g_trou_proche.jpg"]
check("90 s après le dernier point avant un trou : point le plus proche", g.status == G.PROCHE and abs(g.lon - 8.010) < 1e-9 and abs(g.gap - 90) < 1e-6, (g.status, g.lon, g.gap))
check("60 s avant le début : point le plus proche (premier point)", props["h_avant.jpg"].status == G.PROCHE and props["h_avant.jpg"].lat == 45)
check("1 h avant le début : hors parcours", props["i_loin.jpg"].status == G.HORS and "1 h 00 min" in props["i_loin.jpg"].reason, props["i_loin.jpg"].reason)
j = props["j_offset.jpg"]
check("OffsetTimeOriginal prioritaire sur le fuseau", j.status == G.INTERPOLEE and abs(j.lat - a.lat) < 1e-9 and "+1:00" in j.source, (j.status, j.source))
check("sans date", props["k_sans_date.jpg"].status == G.SANS_DATE and props["k_sans_date.jpg"].reason)
lg = props["l_deja.jpg"]
check("déjà localisée : position actuelle lue", lg.current and abs(lg.current[0] - 43.5) < 1e-3 and lg.located)
m = props["m_image.png"]
check("PNG : localisé mais marqué non JPEG", m.located and not m.jpeg and a.jpeg)
check("ordre par heure de prise de vue", list(props)[0] in ("i_loin.jpg",), list(props)[:2])

# hiver (+1 h)
w0 = dt.datetime(2026, 1, 15, 9, 0, tzinfo=U)
gw = gpx(os.path.join(tmp, "hiver.gpx"), [[(iso(w0 + dt.timedelta(seconds=30 * k)), 44 + k * 1e-4, 5, None) for k in range(121)]])
pw = photo("hiver.jpg", dt.datetime(2026, 1, 15, 10, 15, 0))     # 09:15Z → k=30
r = G.propose(G.read_gpx(gw), [pw])[0]
check("interpolée en hiver (+1 h)", r.status == G.INTERPOLEE and abs(r.lat - (44 + 30e-4)) < 1e-9, (r.status, r.lat))

# changements d'heure
z = G.get_zone()
amb = G.to_utc(dt.datetime(2026, 10, 25, 2, 30), z)
check("heure en double (25/10/2026 02:30) signalée", amb.utc is None and "double" in amb.ambiguous, amb)
gap = G.to_utc(dt.datetime(2026, 3, 29, 2, 30), z)
check("heure inexistante (29/03/2026 02:30) signalée", gap.utc is None and "inexistante" in gap.ambiguous, gap)
ok1 = G.to_utc(dt.datetime(2026, 10, 25, 3, 30), z)
check("après le changement d'heure : +1 h", ok1.utc == dt.datetime(2026, 10, 25, 2, 30, tzinfo=U).timestamp())
check("décalage noté dans la photo : pas d'ambiguïté", G.to_utc(dt.datetime(2026, 10, 25, 2, 30), z, 0, 7200).utc
      == dt.datetime(2026, 10, 25, 0, 30, tzinfo=U).timestamp())

# appareil resté à l'heure d'hiver en été : photos 1 h en retard
late = [photo(f"retard{k}.jpg", dt.datetime(2026, 7, 14, 9, 10 + 10 * k, 0)) for k in range(5)]   # vraies : 10:10…
pl = G.propose(tr, late)
check("appareil en retard d'1 h : hors parcours sans décalage", all(p.status == G.HORS for p in pl), [p.status for p in pl])
check("conseil de décalage +1 h", G.offset_hint(tr, pl) == 3600, G.offset_hint(tr, pl))
pl2 = G.propose(tr, late, offset_s=G.parse_offset("+1:00:00"))
check("avec le décalage +1:00:00 : toutes localisées", all(p.status == G.INTERPOLEE for p in pl2))
check("pas de conseil quand tout est localisé", G.offset_hint(tr, pl2) is None)

# décalages saisis
check("parse_offset", (G.parse_offset("90"), G.parse_offset("-1:30"), G.parse_offset("+1:00:00"), G.parse_offset("")) == (90, -90, 3600, 0))
for bad in ("abc", "1:75", "100:00:00", "1:2:3:4"):
    try:
        G.parse_offset(bad)
        check(f"décalage refusé « {bad} »", False)
    except ValueError:
        check(f"décalage refusé « {bad} »", True)

# heures du GPX
check("heure GPX avec décalage +02:00", G.parse_gpx_time("2026-07-14T10:00:00+02:00") == start.timestamp())
check("heure GPX à fractions", abs(G.parse_gpx_time("2026-07-14T08:00:00.250Z") - start.timestamp() - 0.25) < 1e-9)
check("heure GPX sans indication : UTC", G.parse_gpx_time("2026-07-14T08:00:00") == start.timestamp())
check("heure GPX illisible", G.parse_gpx_time("hier") is None and G.parse_gpx_time("2026-13-40T00:00:00Z") is None)

# GPX 1.0 et itinéraire
g10 = os.path.join(tmp, "v10.gpx")
open(g10, "w").write('<?xml version="1.0"?><gpx version="1.0" xmlns="http://www.topografix.com/GPX/1/0"><name>Vieux</name>'
                     '<rte><rtept lat="45" lon="6"><time>2026-07-14T08:00:00Z</time></rtept>'
                     '<rtept lat="45.1" lon="6.1"><time>2026-07-14T08:01:40Z</time></rtept></rte></gpx>')
t10 = G.read_gpx(g10)
check("GPX 1.0 avec itinéraire (rte)", t10.count == 2 and t10.name == "Vieux")
check("interpolation au milieu", abs(G.locate(t10, start.timestamp() + 50).lat - 45.05) < 1e-9)

# antiméridien
ta = G.Track("x", segments=[[G.TrackPoint(0, 0, 179.9), G.TrackPoint(10, 0, -179.9)]])
la = G.locate(ta, 5).lon
check("antiméridien : interpolation par le plus court", abs(abs(la) - 180) < 1e-9, la)

# fichiers refusés
def refused(name, content):
    p = os.path.join(tmp, name)
    open(p, "w").write(content)
    try:
        G.read_gpx(p)
        return False
    except G.GpxError as e:
        print("      ", e)
        return True
check("GPX avec ENTITY refusé", refused("piege.gpx", '<?xml version="1.0"?><!DOCTYPE gpx [<!ENTITY a "aaaa">]><gpx>&a;</gpx>'))
check("XML qui n'est pas un GPX refusé", refused("autre.xml", "<kml></kml>"))
check("GPX sans heure refusé", refused("sansheure.gpx", '<gpx><trk><trkseg><trkpt lat="1" lon="2"/></trkseg></trk></gpx>'))
check("fichier binaire refusé", refused("bin.gpx", "\x00\x01PK"))
check("XML mal formé refusé", refused("casse.gpx", "<gpx><trk>"))
try:
    G.read_gpx(os.path.join(tmp, "absent.gpx"))
    check("GPX absent", False)
except G.GpxError:
    check("GPX absent refusé", True)

# essai en ligne de commande : lecture seule, rien créé dans les dossiers de l'utilisateur
before = snapshot(ph, tmp)
xdg = os.path.join(tmp, "xdg")
os.makedirs(xdg)
env = dict(os.environ, XDG_CACHE_HOME=xdg + "/c", XDG_CONFIG_HOME=xdg + "/f", XDG_DATA_HOME=xdg + "/d", HOME=xdg)
cp = subprocess.run([sys.executable, os.path.join(ROOT, "iphotor.py"), "--gpx", gp, ph], capture_output=True, text=True, env=env)
print(cp.stdout[-2500:])
print(cp.stderr[-800:])
check("essai --gpx : sortie et bilan", cp.returncode == 0 and "Bilan :" in cp.stdout and "Rien n'a été écrit" in cp.stdout)
cp2 = subprocess.run([sys.executable, os.path.join(ROOT, "iphotor.py"), "--gpx", gp, os.path.join(ph), "--decalage", "xx"], capture_output=True, text=True, env=env)
check("essai --gpx : décalage illisible refusé", cp2.returncode == 2 and "illisible" in cp2.stderr)
created = [os.path.join(d, f) for d, _, fs in os.walk(xdg) for f in fs]
check("essai --gpx : aucun fichier créé (cache, réglages, données)", not created, created)
after = snapshot(ph, tmp)
changed = [k for k in diff(before, after) if not k.startswith(xdg) and k != tmp]
check("photos et GPX inchangés (SHA-256, taille, date)", not changed, changed)
shutil.rmtree(tmp, ignore_errors=True)
print(f"RÉSULTAT : {ok}/{ok + fail} vérifications réussies")
sys.exit(1 if fail else 0)
