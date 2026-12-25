"""Construit l'exécutable Windows d'iphotor (à lancer SOUS WINDOWS, Python 3.10+ et PyInstaller).

    py -m pip install pyinstaller pillow pillow-heif
    py packaging\\build_windows.py

Résultat : dist\\iphotor-<version>-windows-x64.zip, qui contient le dossier « iphotor » avec
iphotor.exe (aucune installation de Python nécessaire chez l'utilisateur) et LISEZMOI.txt.
Utilisé par .github/workflows/windows.yml.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, "build", "windows")
DIST = os.path.join(ROOT, "dist")

README = """iphotor {version} pour Windows
============================

Explorateur en LECTURE SEULE de bibliothèques iPhoto et Photos (macOS) et de dossiers d'images.
Les bibliothèques et dossiers consultés ne sont jamais modifiés.

Démarrer
--------
1. Décompressez ce fichier zip où vous voulez (par exemple dans Documents).
2. Ouvrez le dossier « iphotor » puis double-cliquez sur iphotor.exe.

Au premier lancement, Windows peut afficher « Windows a protégé votre ordinateur » :
l'exécutable n'est pas signé numériquement. Cliquez sur « Informations complémentaires »
puis « Exécuter quand même ».

Bibliothèques sur un disque Mac
-------------------------------
Windows ne lit pas, sans logiciel supplémentaire, les disques formatés pour Mac (HFS+ ou APFS).
Copiez la bibliothèque sur un disque NTFS ou exFAT, ou utilisez un pilote qui lit ces formats.

Données d'iphotor
-----------------
  Cache (index, miniatures)            : %LOCALAPPDATA%\\photoexplorer_iphoto
  Préférences, favoris, tags, albums   : %APPDATA%\\iphotor
Supprimer ces dossiers efface les données d'iphotor, jamais vos photos.

Ligne de commande : iphotor.exe --diagnostic   (dépendances et emplacements)

Licence
-------
iphotor est un logiciel libre sous licence MIT : voir LICENSE.txt.
Composants tiers inclus dans ce dossier et ressources utilisées : voir LICENCES-TIERS.txt.

Code source et documentation : page GitHub du projet « iphotor » (lien de la page de téléchargement).
"""

# V4 (étape 6) : ce que l'exécutable embarque, avec ses propres licences (pas sous MIT).
TIERS = """Composants tiers d'iphotor {version} pour Windows
================================================

La licence MIT (LICENSE.txt) couvre le code d'iphotor seulement. Les composants suivants,
embarqués dans ce dossier par PyInstaller ou utilisés à la demande, gardent leurs licences :

Embarqués
  Python (interpréteur et bibliothèque standard) ........ licence PSF
  Tcl/Tk (interface Tkinter) ............................ licence Tcl/Tk (type BSD)
  Pillow (images) ....................................... licence MIT-CMU (HPND)
  Bibliothèques d'images de Pillow (libjpeg-turbo, libpng, zlib, libtiff, libwebp,
  freetype…) ............................................ licences BSD, IJG, zlib, FTL, etc.
  Chargeur PyInstaller .................................. GPL 2 avec exception (l'exécutable
                                                          n'est pas soumis à la GPL)
  Les textes de ces licences sont dans les dossiers *.dist-info de _internal.

Utilisés à la demande (non inclus)
  Fond de carte OpenStreetMap ........ données (c) les contributeurs d'OpenStreetMap, ODbL
  Noms de lieux GeoNames ............. CC BY 4.0
  Modèle DINOv2 (Meta AI) ............ Apache 2.0 (recherche visuelle ; nécessite numpy et
                                       onnxruntime, non inclus dans cette archive)
  LibreOffice (export PDF) ........... MPL 2.0, programme installé séparément
"""


def version() -> str:
    with open(os.path.join(ROOT, "iphotor.py"), encoding="utf-8") as fh:
        m = re.search(r'^APP_VERSION = "([^"]+)"', fh.read(), re.M)
    if not m:
        raise SystemExit("Version introuvable dans iphotor.py")
    return m.group(1)


def make_icon(path: str) -> None:
    """Icône .ico générée à partir du logo dessiné par iphotor (aucun fichier binaire dans le dépôt)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("iphotor_app", os.path.join(ROOT, "iphotor.py"))
    mod = importlib.util.module_from_spec(spec)
    # V4 (A5) : inscrit AVANT l'exécution, comme le ferait un import normal ; sinon dataclasses
    # (Python 3.12+) ne retrouve pas le module de ses classes et la fabrication s'arrête.
    sys.modules["iphotor_app"] = mod
    spec.loader.exec_module(mod)
    img = mod.draw_logo(256, mod.PALETTES["light"]["accent_fill"])
    img.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def main() -> int:
    if os.name != "nt":
        print("Ce script se lance sous Windows (PyInstaller ne produit pas d'exécutable Windows ailleurs).")
        return 1
    import PyInstaller.__main__
    ver = version()
    shutil.rmtree(BUILD, ignore_errors=True)
    os.makedirs(BUILD)
    icon = os.path.join(BUILD, "iphotor.ico")
    make_icon(icon)
    PyInstaller.__main__.run([
        os.path.join(ROOT, "iphotor.py"),
        "--name", "iphotor", "--windowed", "--noconfirm", "--clean",
        "--icon", icon,
        "--paths", ROOT,
        "--collect-submodules", "iphotorlib",
        # captures de la page d'accueil (2.5) : ressources lues à côté de iphotorlib/accueil.py
        "--add-data", f"{os.path.join(ROOT, 'iphotorlib', 'assets')}{os.pathsep}iphotorlib/assets",
        "--distpath", os.path.join(BUILD, "dist"),
        "--workpath", os.path.join(BUILD, "work"),
        "--specpath", BUILD,
    ])
    app_dir = os.path.join(BUILD, "dist", "iphotor")
    with open(os.path.join(app_dir, "LISEZMOI.txt"), "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write(README.format(version=ver))
    with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as src, \
            open(os.path.join(app_dir, "LICENSE.txt"), "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(src.read())
    with open(os.path.join(app_dir, "LICENCES-TIERS.txt"), "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write(TIERS.format(version=ver))
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, f"iphotor-{ver}-windows-x64.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for base, _dirs, files in os.walk(app_dir):
            for f in files:
                full = os.path.join(base, f)
                z.write(full, os.path.join("iphotor", os.path.relpath(full, app_dir)))
    print(f"Archive créée : {out} ({os.path.getsize(out) / 1e6:.1f} Mo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
