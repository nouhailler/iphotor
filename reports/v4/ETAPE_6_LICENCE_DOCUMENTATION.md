# V4 — Étape 6 : licence MIT et documentation

Date : 25/12/2026. Base : `4b98afa` (étape 5). Rien n'est commité avant l'accord de l'auteur.

## 1. Licence MIT

| Exigence (cahier des charges, § 5) | Réalisation |
|---|---|
| Fichier `LICENSE` à la racine | Fait |
| Texte officiel de la licence MIT | Texte de l'OSI / SPDX, sans modification |
| Titulaire vérifié, jamais inventé | `Copyright (c) 2026 contact@swinux.ch` : ligne fournie par l'auteur le 24/12/2026, « tel quel » |
| Badge MIT dans le README | Badge vert « licence MIT » qui mène au fichier `LICENSE` |
| Section « Licence » dans le README | **📜 14. Licence** (aussi dans le sommaire), plus une ligne dans la présentation et le pied de page |
| Code source distribué sous MIT | Écrit en tête de la section, avec la portée : code, tests, scripts, documentation |
| Informations de présentation | *Aide › À propos* (licence, titulaire, attributions OpenStreetMap et GeoNames) ; description du paquet Debian ; accueil, plateforme Windows |
| Licences des dépendances et des modèles | `reports/v4/DEPENDANCES_ET_LICENCES.md`, réécrit, et le tableau de la section Licence du README |
| Ressources tierces à conditions propres | DINOv2 (Apache 2.0), OpenStreetMap (ODbL), GeoNames (CC BY 4.0), police Inter (OFL), LibreOffice (MPL 2.0) : signalées comme **non** couvertes par la licence MIT |
| Ne pas présenter les tiers comme MIT | Encadré « IMPORTANT » du README ; champ `Comment` du fichier `copyright` ; `LICENCES-TIERS.txt` pour Windows |

**Photos et captures.** Le dépôt ne contient aucune photographie réelle :
- les images de test et de démonstration sont générées par les scripts ;
- les captures de `docs/captures/`, `reports/v3/captures/` et `iphotorlib/assets/` ont été faites sur la photothèque de démonstration générée. C'est écrit dans le guide, dans `docs/rapport-modernisation-design.md` et dans `reports/v3/CAPTURES_AVANT_APRES.md`.

## 2. Distribution

- **Paquet Debian** (`packaging/build-deb.sh`) :
  - `copyright` au format DEP-5 : `Files: *`, `Copyright: 2026 contact@swinux.ch`, `License: MIT`, un commentaire sur les ressources tierces, puis le paragraphe `License: MIT` avec le texte complet, repris de `LICENSE` ;
  - `/usr/share/doc/iphotor/LICENSE` ;
  - la description cite maintenant Photos 1 à 10 (et non plus 1 à 4), les versions 2.5 à 3, la V4 en cours et la licence MIT ;
  - contrôles : le fichier `copyright` produit par le script a été généré à part et relu ligne à ligne (format DEP-5) ; `sh -n` sur le script. **Aucun paquet n'a été construit** (accord nécessaire).
- **Archive Windows** (`packaging/build_windows.py`) :
  - `LICENSE.txt`, copie de `LICENSE` avec fins de ligne Windows ;
  - `LICENCES-TIERS.txt` : composants embarqués (Python, Tcl/Tk, Pillow et ses bibliothèques, chargeur PyInstaller) et ressources utilisées à la demande ;
  - une section « Licence » dans `LISEZMOI.txt` ;
  - `py_compile` réussi. Ces fichiers sont non vérifiés en réel : l'exécutable n'a toujours pas été fabriqué (voir § 5).

## 3. Documentation

- **README** :
  - badge MIT ;
  - section Licence, avec un tableau des tiers ;
  - installation Debian : tableau des modules facultatifs (HEIC, PDF par LibreOffice, DINOv2, VLC, exiftool) et ce qui se passe sans eux ;
  - script seul : sous-dossiers d'`iphotorlib` ;
  - Windows : lancement par Python en attendant l'archive (`py -m pip install pillow`, modules facultatifs), contenu de l'archive (licences, pas de numpy ni d'onnxruntime) ;
  - suivi de la V4 mis à jour.
- **Guide des fonctionnalités** (`docs/guide-fonctionnalites.md`) :
  - titre et introduction pour les versions 2 à 4 ;
  - repères refaits : accueil en tableau de bord, barre supérieure, groupes du panneau latéral, menus Outils, Fichier et Aide ;
  - **§ 6 Carte** réécrit. Il décrivait encore une carte « locale, points et graticule » sans téléchargement, ce qui est faux depuis la 2.9.2. Il couvre maintenant : fond OpenStreetMap et cache, tuiles nettes, gestes, noms GeoNames, filtres de période, photos proches, itinéraire ;
  - **§ 9 Statistiques** réécrit, d'après la refonte 2.10 et la V4 (filtres, couverture) ;
  - **sections ajoutées** :
    - § 18 : panneau latéral, grille et écran principal (2.6 à 2.15, V3) ;
    - § 19 : consultation hors ligne et historiques (2.7, 2.16, 2.17) ;
    - § 20 : visionneuse ;
    - § 21 : nuages ;
    - § 22 : doublons et chronologie (V4, étape 1) ;
    - § 23 : licence ;
  - les sections V4 (collections, explorateur EXIF, carnets, journées sur la carte, catalogues, recherche visuelle) étaient déjà écrites au fil des étapes 2 à 5 ;
  - les raccourcis cités ont été vérifiés dans le code (`show_shortcuts`, liaisons).
- **Dépendances et licences** (`reports/v4/DEPENDANCES_ET_LICENCES.md`) : réécrit dans l'état réel. Il couvre la licence et sa diffusion, les dépendances obligatoires et facultatives (avant et depuis la V4) avec leur licence, leur version dans Debian 13 et leur place dans le paquet, les modèles et services tiers, l'archive Windows et les points ouverts.
- **Accueil de l'application** (`iphotorlib/accueil.py`) : la plateforme Windows annonçait « Exécutable autonome iphotor.exe ». Ce texte est remplacé par « Archive en préparation (pas encore publiée) », le lancement par Python et la licence MIT. Le cahier des charges interdit d'annoncer une archive qui n'existe pas.
- **CONTEXT, CHANGELOG** : mis à jour (étape 6, état de la CI, points ouverts).

## 4. Ce qui n'est pas fait à cette étape

- **Captures d'écran** : la mise à jour des captures demandée à l'étape 6 est reportée à l'étape 7. Seules des captures réelles sont permises, et elles se font avec les tests d'interface, que l'auteur a reportés à la fin. Sous Wayland, la capture directe est refusée ; il faudra l'écran virtuel, comme en V3.
- **Tutoriel vidéo** : les écrans datent d'avant la 2.6 (CONTEXT § 8.5) ; il est hors du périmètre de la V4.
- **Tests** : aucun test lancé, sauf la compilation (`py_compile`), `sh -n` et la génération du fichier `copyright`. Il n'y a qu'une modification de code : deux lignes dans *À propos* et trois textes de l'accueil (`test_accueil` ne vérifie que les noms des plateformes, inchangés).

## 5. Points relevés pendant l'étape (pour l'étape 7)

- **CI Windows du push du 24/12** (exécution 51677503442) :
  - compilation, tests de portabilité et **tests unitaires réussis** sous Windows ;
  - les **tests d'interface** ont été annulés au bout de la limite de 40 minutes (`timeout-minutes: 40`) : une suite s'est probablement bloquée sur une fenêtre ;
  - la fabrication de l'exécutable n'a donc pas été tentée, et A5 n'est toujours pas confirmé.

  À examiner à l'étape 7 : quelle suite bloque, limite de temps par suite, fabrication avant les tests d'interface.
- **onnxruntime de Debian** : DINOv2 a été mesuré avec onnxruntime 1.24.3, installé par pip dans `~/.local`. La version 1.21 de Debian, installée par l'auteur le 25/12, n'a pas encore chargé le modèle : le modèle de l'étape 5 était dans un dossier temporaire, qui a été vidé. Pour vérifier, il suffit d'un appel `python3 -s`, une fois le modèle téléchargé par l'application.
- **iphotor installé chez l'auteur** : il charge onnxruntime 1.24.3 et Pillow 12.2, installés par pip, et non les versions de Debian. Ses essais ne couvrent donc pas la configuration d'un poste Debian sans pip.

## 6. Fichiers modifiés

- **Nouveaux** : `LICENSE`, `reports/v4/ETAPE_6_LICENCE_DOCUMENTATION.md`.
- **Modifiés** :
  - `README.md`, `CONTEXT.md`, `CHANGELOG.md` ;
  - `docs/guide-fonctionnalites.md`, `reports/v4/DEPENDANCES_ET_LICENCES.md` ;
  - `packaging/build-deb.sh`, `packaging/build_windows.py` ;
  - `iphotor.py` (*À propos*) et `iphotorlib/accueil.py` (plateforme Windows).
