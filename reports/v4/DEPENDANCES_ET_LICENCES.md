# Dépendances et licences — V4

Première version le 24/12/2026 (étape 0, propositions), mise à jour le 25/12/2026 (étape 6, état
réel de la V4). Versions relevées sur Debian 13 (`apt-cache policy`) ; licences vérifiées sur les
pages officielles citées en fin de document. Ce document n'est pas un avis juridique.

## 1. Licence d'iphotor

| | |
|---|---|
| Licence | **MIT**, texte officiel, fichier [`LICENSE`](../../LICENSE) à la racine |
| Titulaire | `Copyright (c) 2026 contact@swinux.ch`, ligne fournie et confirmée par l'auteur le 24/12/2026 (« tel quel », sans nom ajouté) |
| Portée | le **code** d'iphotor : `iphotor.py`, `iphotorlib/`, `tests/`, `packaging/`, la documentation et les rapports du dépôt |
| Hors portée | dépendances, modèle DINOv2, GeoNames, OpenStreetMap, police Inter (§ 2 et 3) : ils gardent leurs conditions |
| README | badge MIT, section « 📜 14. Licence », pied de page |
| Application | fenêtre *Aide › À propos* : licence, titulaire, attributions OpenStreetMap et GeoNames |
| Paquet Debian | `/usr/share/doc/iphotor/copyright` au format DEP-5 (`License: MIT`, texte complet, commentaire sur les ressources tierces) et `/usr/share/doc/iphotor/LICENSE` |
| Archive Windows | `LICENSE.txt` et `LICENCES-TIERS.txt` (composants embarqués par PyInstaller) à côté de `iphotor.exe` |

Avant l'étape 6, il n'y avait aucune licence : le paquet portait `License: none`.

**Contenus du dépôt qui ne sont pas des photographies réelles** :
- images de test et de démonstration (`tests/fixtures.py`, `tests/demo_carnets.py`, `tests/demo_catalogues.py`, `tests/demo_visuel.py`) **générées par les scripts** ;
- captures d'écran (`docs/captures/`, `reports/v3/captures/`, `iphotorlib/assets/`) faites sur la photothèque de démonstration générée. C'est indiqué dans `docs/guide-fonctionnalites.md`, `docs/rapport-modernisation-design.md` et `reports/v3/CAPTURES_AVANT_APRES.md`.

## 2. Dépendances logicielles

Aucune n'est incluse dans le dépôt ni dans le paquet Debian, qui les déclare. L'archive Windows en embarque certaines : voir § 4.

### Obligatoires

| Dépendance | Rôle | Licence | Debian 13 |
|---|---|---|---|
| Python ≥ 3.10 | langage | PSF | `python3` 3.13.5 |
| Tkinter / Tcl/Tk | interface | PSF / licence Tcl/Tk (type BSD) | `python3-tk` 3.13.5 |
| Pillow | images, EXIF, vignettes, documents | MIT-CMU (HPND) | `python3-pil` 11.1.0 (+ `python3-pil.imagetk`) |

Les formats ODT et DOCX sont écrits avec la bibliothèque standard (`zipfile`, XML) : **aucune dépendance**.

### Facultatives : déjà présentes avant la V4

| Dépendance | Rôle | Licence | Debian 13 | Paquet `.deb` |
|---|---|---|---|---|
| PyGObject, GdkPixbuf, heif-gdk-pixbuf | HEIC, presse-papiers | LGPL | `python3-gi` 3.50, `gir1.2-gdkpixbuf-2.0`, `heif-gdk-pixbuf` 1.23 | Recommends |
| xdg-utils | ouverture par l'application par défaut | MIT | `xdg-utils` | Recommends |
| Police Inter | typographie (V3) | SIL OFL 1.1 | `fonts-inter` 4.1 | Recommends |
| wl-clipboard, xclip | presse-papiers | GPL 3 / GPL 2 | 2.2.1, 0.13 | Suggests |
| exiftool | EXIF des HEIC | Artistic / GPL (Perl) | `libimage-exiftool-perl` 13.25 | Suggests |
| pillow-heif | HEIC via Pillow | BSD-3 (libheif : LGPL) | absent de Debian 13 (pip) | Suggests |
| rawpy | RAW sans aperçu intégré | MIT (LibRaw : LGPL 2.1 / CDDL) | pip | — |
| VLC | lecture des vidéos (programme externe) | GPL 2 / LGPL | `vlc` 3.0.24 | — |

### Facultatives : ajoutées par la V4

| Dépendance | Rôle | Licence | Debian 13 | Paquet `.deb` | Absente |
|---|---|---|---|---|---|
| LibreOffice (Writer) | export **PDF** des carnets et catalogues : conversion de l'ODT par `soffice --headless`, programme externe | MPL 2.0 | `libreoffice-writer` 26.8 | — (lourd, souvent déjà installé) | l'entrée PDF est grisée, avec une explication |
| numpy | recherche visuelle : calcul des similarités ; nécessaire à DINOv2 | BSD-3 | `python3-numpy` 2.2.4 | Suggests | calcul en Python pur (0,56 s pour 100 000 photos) |
| onnxruntime | recherche visuelle : exécution de DINOv2 sur le processeur | MIT | `python3-onnxruntime` 1.21.0 | Suggests | seule l'empreinte intégrée est proposée |

Les deux modules de la recherche visuelle sont détectés sans être importés au démarrage (`deps.py`, `_light`) et apparaissent dans *Aide › Diagnostic*.

Écartés pendant l'étape 0 : ReportLab (le PDF passe par LibreOffice, décision de l'auteur), `python-docx`, `odfpy`, fpdf, WeasyPrint, PyTorch, FAISS, CLIP (licence des poids pas claire, et recherche par texte non demandée).

## 3. Modèles, données et services tiers

| Ressource | Usage | Licence / conditions | Inclus ? | Attribution affichée |
|---|---|---|---|---|
| **DINOv2 ViT-S/14** (Meta AI, `facebook/dinov2-small`), conversion ONNX int8 `onnx-community/dinov2-small` (`onnx/model_int8.onnx`, 24 446 700 octets, SHA-256 `dfce54a839b491f395c516350ebb4a78f947e9170a6beac0f2bc5638e0f09d61`) | recherche visuelle, niveau 2 | **Apache 2.0** (code et poids) | non : téléchargé une fois à la demande, avec confirmation, dans `~/.cache/photoexplorer_iphoto/modeles/` | page *Recherche visuelle* (note du modèle, confirmation du téléchargement) |
| **Tuiles OpenStreetMap** (`tile.openstreetmap.org`) | fond de carte ; cartes figées des carnets et catalogues, composées des seules tuiles en cache | données © les contributeurs d'OpenStreetMap, **ODbL** ; politique d'usage des tuiles (User-Agent, cache, pas de téléchargement massif) | non : cache local | sur la carte ; sur chaque image de carte exportée et dans le pied des documents |
| **GeoNames** (cities1000, admin1, countryInfo) | noms de lieux hors ligne : carte, visionneuse, collections, catalogues | **CC BY 4.0** | non : téléchargé une fois à la demande (≈ 8 Mo) | carte, visionneuse, confirmation du téléchargement, *À propos* |

Seuls ces trois échanges réseau existent, et chacun est désactivable ou se fait sur demande. Aucune photo, aucun nom de fichier ni aucune empreinte n'est transmis. Pour la recherche visuelle, c'est vérifié dans `ETAPE_5_RECHERCHE_VISUELLE.md` § 6.

## 4. Archive Windows (PyInstaller)

| Élément embarqué | Licence |
|---|---|
| Python, bibliothèque standard | PSF |
| Tcl/Tk | licence Tcl/Tk |
| Pillow et ses bibliothèques (libjpeg-turbo, libpng, zlib, libtiff, libwebp, freetype…) | HPND ; BSD, IJG, zlib, FTL… |
| Chargeur PyInstaller | GPL 2 avec exception : l'exécutable produit n'est pas soumis à la GPL |

`packaging/build_windows.py` écrit `LICENSE.txt` et `LICENCES-TIERS.txt` dans l'archive. numpy, onnxruntime et LibreOffice ne sont **pas** embarqués : sous Windows, la recherche visuelle propose l'empreinte intégrée seulement.

Les CI des 24 et 25/12 au matin se sont bloquées sur un test d'interface périmé (`test_gui_v2`, corrigé à l'étape 7), avant la fabrication. La CI du 25/12 à 17 h 27 (exécution 51821807141) a fabriqué et essayé l'exécutable, puis échoué sur un contrôle d'interface (A36, corrigé) ; la CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) réussit entièrement. Le contenu de l'archive (`LICENCES-TIERS.txt` compris) n'a pas été relu à la main. Aucune archive n'est annoncée.

## 5. Points vérifiés à l'étape 7 (25/12/2026)

- **onnxruntime de Debian (1.21)** : le modèle DINOv2 **int8** ne s'y ouvre pas (`NOT_IMPLEMENTED : ConvInteger(10)`). iphotor utilise alors automatiquement la variante **uint8** du même modèle (`model_uint8.onnx`, même dépôt onnx-community, Apache 2.0, 24 446 700 octets, SHA-256 `c179f8f7f592449c4c1bca4cd124a7538021428c5ffb89afde9503935b197efb`). Elle tourne à 42 ms par image avec 1.21, et à 39 ms avec 1.24.3. Ses vecteurs diffèrent un peu de ceux de l'int8 (cosinus médian 0,984), d'où un index séparé (`dinov2-u8`). L'int8 reste préférée quand elle fonctionne. Défaut du paquet Debian, sans effet : environ 570 lignes « Schema error » sur la sortie d'erreur à chaque ouverture du modèle.
- **Pillow 11.1 de Debian** : `python3 -s` n'écarte pas Pillow 12.2, installé dans `/usr/local`. Pour la pile Debian pure, il faut `python3 -S` avec `PYTHONPATH=/usr/lib/python3/dist-packages` : Pillow 11.1.0, numpy 2.2.4, onnxruntime 1.21. Les 9 suites sans interface y réussissent, DINOv2 compris. Les suites d'interface n'ont pas été relancées sur cette pile.

## Sources

- MIT : texte de la licence sur [opensource.org/license/mit](https://opensource.org/license/mit) et [spdx.org/licenses/MIT](https://spdx.org/licenses/MIT.html).
- DINOv2, Apache 2.0 : dépôt `facebookresearch/dinov2` et fiche [facebook/dinov2-base](https://huggingface.co/facebook/dinov2-base/raw/main/README.md). Le passage de CC-BY-NC-4.0 à Apache 2.0 est visible dans [l'historique](https://huggingface.co/facebook/dinov2-base/commit/369b1309d0ea32e09fdc25ee029917e2e5a2db8f).
- Export ONNX : [onnx-community/dinov2-small](https://huggingface.co/onnx-community/dinov2-small/tree/main/onnx).
- OpenStreetMap : [copyright](https://www.openstreetmap.org/copyright), [politique d'usage des tuiles](https://operations.osmfoundation.org/policies/tiles/).
- GeoNames : [geonames.org](https://www.geonames.org/) (CC BY 4.0).
- Paquets Debian : `apt-cache policy`, Debian 13, 25/12/2026.
