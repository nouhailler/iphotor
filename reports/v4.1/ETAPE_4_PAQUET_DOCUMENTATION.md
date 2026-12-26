# Étape 4 — paquet Debian, ffmpeg sous Windows, documentation (4.1.0)

Date : 26/12/2026. Cahier des charges : `CAHIER_DES_CHARGES_EXPORT_VIDEO.md` (§ 8, § 12 et § 16, étape 4).
Statut : **faite**. Essayée par l'auteur sur le paquet d'essai `4.0.0+v41etape4`, puis validée le 26/12.

## 1. Ce qui est fait

**Paquet Debian** (`packaging/build-deb.sh`)
- `ffmpeg` et `libreoffice-writer` sont ajoutés en `Suggests` (Q9 du cahier des charges). Ils ne sont pas installés d'office : la vidéo et le PDF restent facultatifs.
- La description du paquet a une ligne « Version 4.1 » : vidéo d'un itinéraire ou d'un carnet, zoom de la visionneuse.

**`ffmpeg` sous Windows** (`iphotorlib/video.py`, `_windows_candidates`)
- iphotor le cherche d'abord dans le `PATH`, puis dans l'ordre :
  - à côté d'`iphotor.exe` (ou dans son dossier `ffmpeg\bin`) ;
  - dans `Program Files`, `Program Files (x86)` et `%LOCALAPPDATA%` (sous-dossier `ffmpeg\bin` ou `ffmpeg`) ;
  - dans les dossiers de winget (`WinGet\Links`, et les paquets `*FFmpeg*`) ;
  - dans ceux de Chocolatey (`ProgramData\chocolatey\bin`) et de Scoop (`scoop\shims`) ;
  - dans `C:\ffmpeg\bin`.
- Le message d'installation propose `winget install Gyan.FFmpeg` et cite le site officiel, en texte seulement. iphotor ne télécharge rien.
- L'archive Windows n'embarque pas `ffmpeg`, pour des raisons de taille et de licence.

**Diagnostic** (`iphotorlib/deps.py`) : *Aide › Diagnostic* indique maintenant si LibreOffice et `ffmpeg` sont présents, avec le paquet à installer.

**Documentation**
- `README.md` : une ligne dans les fonctions ; une section « Version 4.1 — vidéo d'un voyage (en développement, non publiée) » ; `ffmpeg` dans les dépendances, les modules facultatifs et la partie Windows ; les étapes 4.1 dans l'état du projet.
- `docs/guide-fonctionnalites.md` : la section « Vidéo d'un itinéraire ou d'un carnet (4.1) » ; le zoom dans le tableau de la visionneuse.
- `CHANGELOG.md` : une section « [4.1.0] — non publiée ».

## 2. Vérifications faites

| Essai | Résultat |
|---|---|
| Compilation (`iphotor.py`, `video.py`, `deps.py`) ; `sh -n` sur `build-deb.sh` | OK |
| `ruff` sur `video.py` et `deps.py` | aucun avertissement |
| `test_lib` (dont le diagnostic) | 25 OK |
| `deps.report_lines()` sous Debian | « ✔ LibreOffice (/usr/bin/soffice) » et « ✔ ffmpeg (/usr/bin/ffmpeg) » |
| `_windows_candidates` avec des variables d'environnement simulées | 10 emplacements, dans l'ordre prévu |
| Paquet d'essai `4.0.0+v41etape4` | `Suggests` corrects ; programme, 36 modules, README, CHANGELOG, guide et CONTEXT identiques au dépôt |

## 3. Ce qui n'est pas fait ou pas vérifié

- La recherche d'`ffmpeg` **n'a pas été essayée sous Windows**. Elle le sera par la CI à l'étape 5 si un test y est ajouté ; sinon, à la main.
- Le paquet d'essai `4.0.0+v41etape4` a été fabriqué et vérifié : il suggère `ffmpeg` et `libreoffice-writer`, et son code et sa documentation sont identiques au dépôt.
- Les captures de la documentation et la vidéo d'exemple réelle sont prévues à l'étape 5.
