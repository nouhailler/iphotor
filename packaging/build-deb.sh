#!/bin/sh
# Construit le paquet Debian d'iphotor : ./packaging/build-deb.sh
# Résultat : dist/iphotor_<version>_all.deb
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
VERSION=${IPHOTOR_DEB_VERSION:-$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' "$ROOT/iphotor.py")}   # V3 : version de test possible
[ -n "$VERSION" ] || { echo "Version introuvable dans iphotor.py" >&2; exit 1; }

PKG=iphotor_${VERSION}_all
BUILD=$(mktemp -d)
trap 'rm -rf "$BUILD"' EXIT
D="$BUILD/$PKG"

install -Dm755 "$ROOT/iphotor.py"          "$D/usr/bin/iphotor"
for f in "$ROOT"/iphotorlib/*.py "$ROOT"/iphotorlib/*/*.py; do      # V4 : sous-paquets (documents/…)
    rel="${f#"$ROOT"/iphotorlib/}"
    install -Dm644 "$f" "$D/usr/share/iphotor/iphotorlib/$rel"
done
for f in "$ROOT"/iphotorlib/assets/*.png; do      # captures de la page d'accueil (2.5)
    [ -f "$f" ] && install -Dm644 "$f" "$D/usr/share/iphotor/iphotorlib/assets/$(basename "$f")"
done
install -Dm644 "$HERE/iphotor.desktop"     "$D/usr/share/applications/iphotor.desktop"
install -Dm644 "$HERE/iphotor.svg"         "$D/usr/share/icons/hicolor/scalable/apps/iphotor.svg"
install -Dm644 "$ROOT/README.md"           "$D/usr/share/doc/iphotor/README.md"
install -Dm644 "$ROOT/CONTEXT.md"          "$D/usr/share/doc/iphotor/CONTEXT.md"
install -Dm644 "$ROOT/LICENSE"             "$D/usr/share/doc/iphotor/LICENSE"
for f in guide-fonctionnalites.md guide-securite-donnees.md; do
    [ -f "$ROOT/docs/$f" ] && install -Dm644 "$ROOT/docs/$f" "$D/usr/share/doc/iphotor/$f"
done
gzip -9n -c "$ROOT/CHANGELOG.md" > "$BUILD/changelog.gz"
install -Dm644 "$BUILD/changelog.gz"       "$D/usr/share/doc/iphotor/changelog.gz"
# V4 (étape 6) : licence MIT, au format DEP-5 ; le texte vient du fichier LICENSE du dépôt.
{
    printf '%s\n' "Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/" \
        "Upstream-Name: iphotor" "Source: https://github.com/nouhailler/iphotor" "" \
        "Files: *" "Copyright: 2026 contact@swinux.ch" "License: MIT" \
        "Comment: La licence MIT couvre le code d'iphotor seulement. Ressources tierces" \
        " (non incluses dans ce paquet, utilisées à la demande) : modèle DINOv2 de Meta AI" \
        " (Apache 2.0) ; noms de lieux GeoNames (CC BY 4.0) ; contexte Wikipédia (CC BY-SA 4.0," \
        " articles et URL cités dans les exports) ; fond de carte OpenStreetMap" \
        " (données © les contributeurs d'OpenStreetMap, ODbL). Voir README.md, section Licence." \
        "" "License: MIT"
    sed -n '/^Permission is hereby granted/,$p' "$ROOT/LICENSE" | sed 's/^$/./; s/^/ /'
} > "$BUILD/copyright"
install -Dm644 "$BUILD/copyright"          "$D/usr/share/doc/iphotor/copyright"

SIZE=$(du -sk "$D/usr" | cut -f1)
mkdir -p "$D/DEBIAN"
cat > "$D/DEBIAN/control" <<CTRL
Package: iphotor
Version: $VERSION
Section: graphics
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-tk, python3-pil, python3-pil.imagetk
Recommends: xdg-utils, python3-gi, gir1.2-gdkpixbuf-2.0, gir1.2-gtk-3.0, heif-gdk-pixbuf, fonts-inter
Suggests: ffmpeg, libreoffice-writer, wl-clipboard, xclip, libimage-exiftool-perl, python3-pillow-heif, python3-numpy, python3-onnxruntime
Installed-Size: $SIZE
Maintainer: Mainteneurs d'iphotor <iphotor@users.noreply.github.com>
Description: explorateur en lecture seule de bibliothèques iPhoto et Photos
 iphotor permet de parcourir sous Linux une ancienne bibliothèque iPhoto
 ou Photos 1 à 10 (macOS) en conservant son organisation : albums, dossiers,
 événements, légendes, commentaires et notes. Les photos HEIC et l'aperçu
 intégré des fichiers RAW (CR2, NEF, DNG…) sont affichés.
 .
 Le mode « Explorer un dossier » affiche aussi les images (JPG, PNG, GIF,
 BMP, TIFF) de n'importe quel dossier, sous-dossiers compris.
 .
 Les photos, albums, événements et dossiers peuvent être copiés vers un
 dossier de destination, une photo peut être copiée dans le presse-papiers,
 marquée comme favorite ou classée par tags, et ses informations EXIF
 affichées.
 .
 Version 2 : sélection multiple et actions groupées, recherche avancée
 multicritère (dates, appareil, objectif, ISO, GPS, tags…), chronologie,
 albums virtuels multi-sources et albums intelligents, détection des
 doublons, comparaison de photos, statistiques, carte hors ligne des photos
 géolocalisées, diaporama, export CSV / JSON des métadonnées.
 .
 Versions 2.5 à 3 : carte OpenStreetMap, noms de lieux hors ligne
 (GeoNames), itinéraires, historiques des bibliothèques et des dossiers,
 interface « Photo Library Studio » (thème sombre par défaut).
 .
 Version 4 : collections intelligentes à groupes ET / OU,
 explorateur EXIF, carnets de voyages et catalogues exportés en HTML, ODT,
 Word et PDF, recherche visuelle locale facultative (aucune photo envoyée).
 .
 Version 4.1 : vidéo MP4 d'un itinéraire ou d'un carnet de voyage (carte,
 journées, photos, légendes ; ffmpeg facultatif), zoom visible dans la
 visionneuse.
 Version 4.1.1 : parcours en GPX, KML ou KMZ, journées sous chaque lieu de
 la carte, mini-carte du point GPS dans la fenêtre EXIF, vidéo affinée.
 Version 4.1.2 : préparation des tuiles nécessaires à la vidéo sur demande,
 avec progression et annulation ; l'export reste hors ligne.
 Version 4.1.3 : contexte Wikipédia relu sur la première diapo, zoom maximal des cartes
 et préchargement allégé ; la fabrication du MP4 reste hors ligne.
 Version 4.1.4 : vignette du parcours du jour et repère GPS sur chaque photo en mode carte ;
 la fabrication du MP4 reste hors ligne.
 Version 4.1.5 : sablier sur le bouton « Créer la vidéo… » pendant les réglages et la fabrication,
 avec restauration à la fin, à l’annulation ou en cas d’erreur.
 Version 5.0.0 : mode WRITE, sur demande, pour les seules coordonnées GPS des JPEG d'un dossier
 exploré (une photo, une sélection, ou un parcours GPX), avec prévisualisation, confirmation,
 sauvegarde vérifiée, vérification complète et restauration exacte ; ExifTool
 (libimage-exiftool-perl) requis. Les bibliothèques iPhoto et Photos restent en lecture seule.
 Version 5 (en développement) : modification des coordonnées GPS des JPEG du mode
 dossier, avec sauvegarde vérifiée ; étape 3 : saisie sur carte, prévisualisation,
 écriture vérifiée et restauration de l'original (ExifTool nécessaire).
 .
 Logiciel libre sous licence MIT.
 .
 La bibliothèque n'est jamais modifiée : l'index et les miniatures sont
 stockés dans ~/.cache/photoexplorer_iphoto/, les favoris, les tags et les
 albums virtuels dans ~/.local/share/iphotor/.
CTRL
cat > "$D/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
fi
exit 0
POST
chmod 755 "$D/DEBIAN/postinst"
cp "$D/DEBIAN/postinst" "$D/DEBIAN/postrm"

mkdir -p "$ROOT/dist"
dpkg-deb --root-owner-group -Zxz --build "$D" "$ROOT/dist/$PKG.deb"
echo "Paquet créé : dist/$PKG.deb"
