# Dépendances et licences — état 3.0.0 et propositions V4

Vérifié le 24/12/2026 sur Debian 13 (`apt-cache policy`) et, pour les modèles, sur les pages
officielles citées. Ce document n'est pas un avis juridique : chaque licence est à relire à la
version effectivement retenue.

## 1. Licence d'iphotor

- **Aujourd'hui : aucune.** `packaging/build-deb.sh` écrit `License: none` et « Aucune licence n'est
  encore précisée par l'auteur » ; le README le dit aussi ; GitHub ne détecte aucune licence.
- **Demande V4 : MIT**, pour le code d'iphotor seulement.
- **Titulaire des droits : non établi dans le dépôt.** Seuls apparaissent l'identifiant GitHub
  `nouhailler` et l'auteur Git `nouhailler` (les commits « iphotor <iphotor@users.noreply.github.com> »
  et la mention « Mainteneurs d'iphotor » du paquet ne désignent personne). **À confirmer par
  l'auteur** avant d'écrire `LICENSE` ; en attendant, aucun nom ne sera inscrit.
- La licence MIT ne s'appliquera pas aux ressources tierces ci-dessous, ni aux captures d'écran de
  `docs/` qui montrent des photos de l'auteur (à vérifier : captures faites sur la photothèque de
  démonstration ou sur une photothèque personnelle).

## 2. Dépendances actuelles

| Dépendance | Rôle | Statut | Licence | Debian 13 |
|---|---|---|---|---|
| Python 3.10+ | langage | obligatoire | PSF | `python3` |
| Tkinter / Tcl/Tk | interface | obligatoire | PSF / licence Tcl (BSD) | `python3-tk` |
| Pillow | images, EXIF, vignettes | obligatoire | MIT-CMU (HPND) | `python3-pil`, `python3-pil.imagetk` |
| PyGObject + GdkPixbuf + heif-gdk-pixbuf | affichage HEIC | facultatif (Recommends) | LGPL | `python3-gi`, `gir1.2-gdkpixbuf-2.0`, `heif-gdk-pixbuf` |
| pillow-heif | HEIC via Pillow | facultatif | BSD-3 (libheif : LGPL) | absent de Debian 13 (pip) |
| rawpy | RAW sans aperçu | facultatif | MIT (LibRaw : LGPL / CDDL) | pip |
| exiftool | EXIF rares | facultatif | Perl (Artistic / GPL) | `libimage-exiftool-perl` |
| wl-clipboard, xclip, xdg-utils | presse-papiers, ouverture | facultatif | GPL / MIT | paquets Debian |
| Police Inter | typographie V3 | recommandée, non embarquée | SIL OFL 1.1 | `fonts-inter` |
| PyInstaller (fabrication Windows) | exécutable | outil de construction | GPL 2 avec exception (l'exécutable produit n'est pas soumis à la GPL) | `python3-pyinstaller` 6.13 |

Remarque : sur le poste de l'auteur, `python3` charge Pillow 12.2 depuis
`/usr/local/lib/python3.13/dist-packages` (installation pip), pas le paquet Debian 11.1 ; le paquet
Debian d'iphotor dépend de `python3-pil` : les essais doivent aussi couvrir Pillow 11.1.

## 3. Données et services tiers

| Ressource | Usage | Licence / conditions | Déjà affiché |
|---|---|---|---|
| Tuiles OpenStreetMap (`tile.openstreetmap.org`) | fond de carte, à la demande | données © contributeurs OSM, **ODbL** ; politique d'usage des tuiles (User-Agent, pas de téléchargement massif, cache) | oui, sur la carte |
| GeoNames (cities1000, admin1, countryInfo) | noms de lieux hors ligne, téléchargés une fois à la demande | **CC BY 4.0** | oui, dans la carte et la visionneuse |

V4 : les documents (carnet, catalogue) qui contiennent une carte devront porter la mention
« © les contributeurs d'OpenStreetMap » ; ceux qui citent des lieux GeoNames, la mention GeoNames.

## 4. Propositions pour la V4

### 4.1 Documents (carnet de voyages, catalogues)

| Format | Proposition | Dépendance | Licence |
|---|---|---|---|
| HTML autonome | écrit par iphotor (dossier + images copiées) | aucune | — |
| ODT | écrit par iphotor : archive zip + XML OpenDocument (`content.xml`, `styles.xml`, `manifest.xml`, images dans `Pictures/`) | aucune (bibliothèque standard) | — |
| DOCX | écrit par iphotor : archive zip + XML Office Open (`document.xml`, relations, images dans `word/media/`) | aucune | — |
| PDF | **décision à prendre**, trois options : | | |
| | a. ReportLab (facultatif, recommandé) : vrai texte, images, pagination | `python3-reportlab` 4.3.1 (Debian), pip sous Windows | BSD |
| | b. conversion de l'ODT par LibreOffice sans affichage, si installé | `libreoffice-writer` (déjà sur le poste de l'auteur) | MPL 2.0 |
| | c. écrivain PDF minimal écrit pour iphotor (polices standard, JPEG) | aucune | — (plus de code à maintenir ; césure et mise en page limitées) |

Recommandation : **a** comme voie principale (Recommends du paquet Debian, embarquée dans
l'exécutable Windows), **b** en secours ; le bouton PDF explique ce qui manque si aucune n'est
disponible. Écarté : `python3-docx` (1.1.2, MIT) et `python3-odf` (1.4.2, Apache 2.0 / GPL) seraient
possibles, mais les formats peuvent être écrits sans eux ; `python3-fpdf` (LGPL 3, gestion des
polices Unicode moins sûre) ; WeasyPrint (absent de Debian 13).

### 4.2 Recherche visuelle (facultative)

| Élément | Proposition | Taille | Licence | Debian 13 |
|---|---|---|---|---|
| Niveau 1 | pHash existant + histogrammes (Pillow) | — | — | — |
| `numpy` | calcul des similarités | ≈ 20 Mo | BSD-3 | `python3-numpy` 2.2.4 (déjà installé chez l'auteur) |
| `onnxruntime` | exécution du modèle sur CPU | ≈ 30 Mo | MIT | `python3-onnxruntime` 1.21.0 |
| Modèle DINOv2 ViT-S/14 (Meta), export ONNX `onnx-community/dinov2-small` | vecteurs d'image (384 dimensions) | 88,5 Mo (fp32), 44 Mo (fp16), 24 Mo (int8) | **Apache 2.0** (code et poids, relicenciés depuis CC BY-NC 4.0) | téléchargé à la demande |

Écartés :
- **CLIP d'OpenAI** : le code est MIT, mais la licence des **poids** n'est pas énoncée clairement
  (les copies officielles n'en portent pas) ; inutile ici car la recherche demandée part d'une image,
  pas d'un texte.
- PyTorch (`python3-torch`, plusieurs centaines de Mo) : trop lourd pour la configuration minimale.
- FAISS : inutile jusqu'à plusieurs centaines de milliers de photos (produit scalaire `numpy`).

Le modèle ne serait pas embarqué dans le paquet : téléchargé à la demande depuis Hugging Face avec
contrôle d'empreinte, stocké dans le cache, supprimable depuis Réglages. Aucune photo n'est
transmise ; le seul échange réseau est ce téléchargement.

### 4.3 Jeu de démonstration

Images **générées** par `tests/fixtures.py` (aucune photo réelle, déjà le cas). Pour la recherche
visuelle, un jeu généré à similarités connues (mêmes scènes recadrées, recompressées, recolorées,
tournées ; scènes différentes) ; si des photographies réelles libres de droits sont ajoutées, leur
provenance et leur licence (CC0 de préférence) seront consignées dans `tests/donnees/PROVENANCE.md`.

## Sources

- DINOv2, licence Apache 2.0 : dépôt officiel `facebookresearch/dinov2` et fiche
  [facebook/dinov2-base](https://huggingface.co/facebook/dinov2-base/raw/main/README.md)
  (changement CC-BY-NC-4.0 → Apache 2.0 visible dans
  [l'historique](https://huggingface.co/facebook/dinov2-base/commit/369b1309d0ea32e09fdc25ee029917e2e5a2db8f)).
- Export ONNX : [onnx-community/dinov2-small](https://huggingface.co/onnx-community/dinov2-small/tree/main/onnx).
- CLIP : [openai/CLIP](https://github.com/openai/CLIP) (code MIT, poids sans licence explicite).
- Paquets Debian : `apt-cache policy`, Debian 13, 24/12/2026.
