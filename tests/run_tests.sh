#!/bin/sh
# Suite complète des tests d'iphotor : ./tests/run_tests.sh
# 1. compilation  2. tests unitaires (iphotorlib, cœur)  3. non-régression 1.x  4. parcours V2  5. 2.1
# 6. page d'accueil (2.5)  7. espaces V4  8. export vidéo (4.1)  9. mode WRITE et GPX (5.0)
# Les tests d'interface nécessitent un affichage (ils sont ignorés sinon).
set -e
cd "$(dirname "$0")/.."
echo "== Compilation"
python3 -m py_compile iphotor.py iphotorlib/*.py iphotorlib/*/*.py tests/*.py
echo "== Tests unitaires"
python3 -m unittest discover -s tests -p "test_lib.py" 2>&1 | tail -n 3
python3 -m unittest discover -s tests -p "test_core.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"
python3 tests/test_osutil.py 2>&1 | grep -E "^(Ran|OK|FAILED)"
python3 -m unittest discover -s tests -p "test_design.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"   # V3 : design system
python3 -m unittest discover -s tests -p "test_v4.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"       # V4 : groupes, EXIF, lieux, migration
python3 -m unittest discover -s tests -p "test_lieux.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"    # villes : autres noms (après la 5.0.0)
python3 -m unittest discover -s tests -p "test_carnets.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"  # V4 : carnets de voyages, documents
python3 -m unittest discover -s tests -p "test_catalogues.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"  # V4 : catalogues, mise en page
python3 -m unittest discover -s tests -p "test_visuel.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"  # V4 : recherche visuelle locale
python3 -m unittest discover -s tests -p "test_video.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"   # 4.1 : export vidéo
python3 -m unittest discover -s tests -p "test_parcours.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"   # 4.1.1 : parcours GPX, KML, KMZ
python3 tests/test_gpxsync.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT"                                  # 5.0 : positions d'après un parcours GPX
echo "== Mode WRITE (5.0) : sécurité, intégrité, sauvegardes, restauration (ExifTool requis)"
python3 -m unittest discover -s tests -p "test_write_gps.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"
echo "== Bibliothèques Photos 5 à 10"
python3 -m unittest discover -s tests -p "test_photos_versions.py" 2>&1 | grep -E "^(Ran|OK|FAILED)"
echo "== Non-régression (interface 1.x)"
python3 tests/regression_gui.py | grep -E "ÉCHEC|RÉSULTAT"
echo "== Parcours utilisateurs V2"
python3 tests/test_gui_v2.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT|^OK$|FAILED"
echo "== Améliorations 2.1"
python3 tests/test_gui_21.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT|FAILED"
echo "== Page d'accueil (2.5)"
python3 tests/test_accueil.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT|^Ran|^OK|FAILED"
echo "== Espaces V4 (collections, EXIF, carnets, carte par journées, catalogues, recherche visuelle)"
python3 tests/test_gui_v4.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT|^Ran|^OK|FAILED"
echo "== Export vidéo (4.1)"
python3 tests/test_gui_video.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT|^Ran|^OK$|FAILED"
echo "== Mode WRITE dans l'interface (5.0)"
python3 tests/test_gui_write.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT"
python3 tests/test_gui_gpx.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT"
python3 tests/test_gui_gpx_ecriture.py 2>&1 | grep -E "ÉCHEC|RÉSULTAT"
echo "== Fermetures (V4, A19)"
python3 tests/fermeture_gui.py 3 2>&1 | grep -E "ÉCHEC|RÉSULTAT"
echo "== Cohérence de l'index (démo)"
TMP=$(mktemp -d)
python3 tests/fixtures.py "$TMP/src" > /dev/null
XDG_CACHE_HOME="$TMP/cache" python3 iphotor.py --verifier -b "$TMP/src/iPhoto Library" | tail -n 1
rm -rf "$TMP"
