# Formats d'image et mode WRITE

> La détection se fonde sur le **contenu** du fichier ; l'extension doit en plus être une extension
> JPEG, parce qu'ExifTool choisit le format d'après elle. Un format n'est activé qu'après des tests
> réels avec ExifTool (cahier des charges, § 6.2).

## 1. État par format

| Format | Écriture GPS | Statut | Justification |
|---|---|---|---|
| **JPEG** (`.jpg`, `.jpeg`, `.jpe`, toutes casses) | **activée** | FONCTIONNEL ET VÉRIFIÉ sur JPEG générés ; essayé par l'auteur sur ses JPEG Nikon (29/12/2026) | tests d'intégrité, `tests/test_write_gps.py` |
| JPEG nommé `.png`, `.jfif`, `.jif` ou sans extension | refusée dès l'inspection | — | ExifTool 13.25 refuse de l'écrire (« Can't create JPEG files from other types ») : message « Renommez-le en .jpg » |
| TIFF | refusée | en attente de validation | pas d'essai d'intégrité |
| HEIC / HEIF | refusée | en attente de validation | aucun échantillon réel disponible ; lecture seule |
| DNG | refusée | en attente de validation | — |
| RAW (CR2, CR3, NEF, ARW, ORF, RW2, RAF, PEF, SRW…) | refusée | en attente de validation | aucun échantillon réel |
| PNG, WebP, BMP, GIF | refusée | non prévu | — |
| Vidéos | refusée | hors périmètre | — |

## 2. Variantes de JPEG vérifiées

Chacune est générée (Pillow, puis ExifTool pour XMP, IPTC et la vignette), écrite, relue et
restaurée par `Integrite.test_integrite_de_chaque_variante` :

| Variante | Contenu |
|---|---|
| `plain` | EXIF sans GPS |
| `gps` | EXIF avec GPS (modification de coordonnées existantes) |
| `full` | GPS, orientation 6, profil ICC sRGB, bloc MakerNotes (256 octets, constructeur inconnu), XMP (`dc:title`), IPTC (`Keywords`), vignette EXIF |
| `vignette` | comme `full`, sans GPS : le bloc GPS ajouté **déplace la vignette** (pointeur `ThumbnailOffset`), vignette relue identique |
| `noexif` | aucun EXIF (ExifTool crée aussi `ExifByteOrder`, `ResolutionUnit`, `X/YResolution`, `YCbCrPositioning`) |
| `gray` | niveaux de gris |
| `progressive` | JPEG progressif |

Plus un JPEG **tronqué** : refusé, original jamais remplacé.

## 3. MakerNotes réels

Les MakerNotes générés sont un bloc d'octets opaques : ExifTool ne sait pas les analyser et les
recopie tels quels (vérifié octet pour octet). Les MakerNotes d'un vrai appareil (Nikon, Canon…)
sont analysés par ExifTool : ils ne sont **pas** reproduits par les tests automatiques. Ils ont été
vus par l'auteur, sur ses propres JPEG Nikon (essais du 29/12/2026) : la vérification a d'abord
refusé l'écriture parce que la vignette et l'aperçu étaient déplacés ; la correction admet ces
pointeurs seulement si les images incorporées sont relues identiques.

## 4. Ce qu'il faudrait pour activer un autre format

1. Des fichiers réels, non privés, de plusieurs appareils.
2. Les six contrôles d'intégrité du cahier (§ 8) passés sur chacun : sauvegarde, GPS relu par deux
   lecteurs, métadonnées non ciblées, pixels décodés, lisibilité, restauration exacte.
3. Pour les RAW : un lecteur de pixels indépendant (Pillow ne les lit pas) ; à défaut, le format
   reste en lecture seule.
