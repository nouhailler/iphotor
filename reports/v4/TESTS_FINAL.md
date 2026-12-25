# Tests finaux — iphotor 4.0.0

Date : 25/12/2026 (étape 7). Machine : Debian 13, Python 3.13, 16 processeurs.

- **Affichage** : chaque suite d'interface tourne sur son propre écran virtuel Xephyr (1600 × 1000), dans un profil isolé : préférences, cache et données dans un dossier temporaire.
- **Données** : la photothèque et le dossier de démonstration sont générés par `tests/fixtures.py`. Aucune donnée réelle n'est lue.
- **Lecture seule** : chaque suite d'interface compare, avant et après, l'empreinte de chaque fichier des sources (SHA-256, taille, date).

Tous les résultats ci-dessous ont été **obtenus le 25/12/2026 sur le code de la 4.0.0**. Aucun test n'a été retiré ni affaibli. Deux tests ont été corrigés parce qu'ils étaient périmés (§ 3).

## 1. Passage complet : `tests/run_tests.sh`

Lancé deux fois sur un écran Xephyr :

- **1er passage** (`:46`) : 290 s, code 0, `test_gui_v4` à 41 contrôles.
- **Passage final** (`:55`), sur le code définitif : après l'ajout du contrôle « 0 panneau » et les corrections A32 (texte) et A34 (styles des onglets). Durée **294 s**, code de sortie **0**.

Le tableau donne le passage final.

| Suite | Résultat |
|---|---|
| Compilation (`py_compile` de tout le code, sous-paquets compris) | OK |
| `test_lib` | 25 tests OK |
| `test_core` | 6 tests OK |
| `test_osutil` | 13 tests OK, 1 sauté (propre à Windows) |
| `test_design` | 8 tests OK |
| `test_v4` (collections, métadonnées, EXIF, tuiles, chronologie) | 18 tests OK |
| `test_carnets` | 12 tests OK |
| `test_catalogues` | 17 tests OK |
| `test_visuel` | 13 tests OK, 1 sauté (DINOv2 : modèle absent de cet environnement ; voir § 2) |
| `test_photos_versions` (Photos 5 à 10) | 8 tests OK |
| `regression_gui` (interface 1.x) | **49/49** |
| `test_gui_v2` (parcours V2) | **67/67** |
| `test_gui_21` (améliorations 2.1) | **44/44** |
| `test_accueil` (accueil 2.5 et V3) | **36/36** |
| `test_gui_v4` (espaces V4) | **42/42** |
| `fermeture_gui 3` (A19) | **12/12** fermetures sans erreur |
| `iphotor --verifier` (index de la démo) | cohérent ✔ |

Bilan : **120 tests unitaires** (2 sautés) et **250 contrôles d'interface** dans la même exécution, tous réussis.

## 2. Exécutions complémentaires

| Exécution | Résultat |
|---|---|
| `test_gui_v4`, relancé seul après l'ajout du contrôle « 0 panneau » (A32), puis après A34 | **42/42** en 39 s, les deux fois |
| `test_visuel` avec le modèle DINOv2 (`IPHOTOR_VISUEL_MODELES`), onnxruntime 1.24.3 (pip) | 13/13 : variante int8 choisie, clé `dinov2` |
| `test_visuel` avec le modèle DINOv2, onnxruntime 1.21 (Debian) | 13/13 : variante uint8 choisie automatiquement, clé `dinov2-u8` |
| **Pile Debian 13 pure**, sans aucun paquet pip : `python3 -S`, `PYTHONPATH=/usr/lib/python3/dist-packages`, soit Pillow 11.1.0, numpy 2.2.4, onnxruntime 1.21 | les 9 suites sans interface OK : 25, 6, 8, 18, 12, 17, 13 (DINOv2 compris), 8, 13 (1 sauté) |

La dernière ligne referme le point ouvert à l'étape 6 : sur ce poste, Pillow 12.2 est installé dans `/usr/local`, et `python3 -s` ne l'écartait pas. Les suites d'interface n'ont pas été relancées sur cette pile pure.

### Contenu de `test_gui_v4` (nouveau, 42 contrôles)

Le parcours se fait dans la vraie application. Les dialogues sont remplis et validés comme le ferait l'utilisateur.

| Partie | Contrôles |
|---|---|
| 0. Panneau | les lanceurs Explorateur EXIF et Recherche visuelle (ANALYSE), Carnets (CARTOGRAPHIE) et Catalogues (PUBLICATION) sont dans le bon groupe et ouvrent le bon espace |
| A. Collections intelligentes | groupe OU dans un ET : le compte en direct est **égal à une requête SQL directe** sur l'index ; création par le dialogue ; contenu à l'ouverture ; duplication (mêmes critères, originale intacte) |
| B. Explorateur EXIF | 9 champs avec leur couverture ; valeurs des appareils ; *Voir les photos* remplit la grille ; comparaison de deux valeurs |
| C. Carnet de voyage | création depuis la sélection par le dialogue ; vidéos ignorées ; journées ; *Plus tard* place la photo après sa voisine du même jour ; export dans les 4 formats, chacun vérifié (voir ci-dessous) |
| D. Carte par journées | liste par journées ; clic sur un jour → son itinéraire ; plage horaire appliquée sans perdre le jour ; *Créer le carnet…* depuis la carte |
| E. Catalogue | création par le dialogue ; la première photo descend d'un rang ; une photo écartée est absente du document ; export dans les 4 formats, vérifié |
| F. Recherche visuelle | indexation, arrêt, reprise **sans recalcul** des photos déjà faites ; recherche depuis une photo, la photo source étant exclue des résultats ; suppression de l'index seul |
| Fin | sources strictement inchangées ; aucune erreur Tk |

Vérification de chaque format exporté :

- **HTML** : `index.html` existe, chaque image qu'il cite est présente dans le dossier, et il ne contient aucune adresse `http`.
- **ODT et DOCX** : archive valide, parties obligatoires présentes, images incluses.
- **PDF** : signature `%PDF-`. Ce format n'est vérifié que si LibreOffice est installé, ce qui est le cas ici.

## 3. Tests corrigés (périmés, non affaiblis)

| Test | Problème | Correction |
|---|---|---|
| `test_gui_v2` (après B7) | attendait un dialogue « Album intelligent », renommé « Collection intelligente » à l'étape 2. Le test restait bloqué jusqu'à la limite de 1 800 s ; c'est la cause de l'arrêt de la CI Windows (A26). | attend le nouveau titre ; les 67 contrôles sont conservés |
| `gui_harness.on_modal` | n'avait pas de fin quand le dialogue attendu n'arrivait pas | si le dialogue attendu n'est pas venu au bout de 10 s, **échec enregistré**, puis le dialogue modal ouvert à la place est fermé pour que la suite continue. Le test devient plus strict. |
| `perf_gui.py` | supposait la pagination par 100 ; en défilement continu, l'attente allait toujours au bout de la limite (A29) | la mesure force la pagination, comme `regression_gui` (A12) |

## 4. Performances de l'interface (`tests/perf_gui.py 10000 50000 100000`)

Bibliothèques synthétiques, index déjà construit, pages de 100 photos, écran Xephyr.

| Photos | Première page | Vignettes de la page 1 | Page suivante (avec vignettes) | Dessin de la grille (A22) | Redessin après redimensionnement | Chronologie | Mémoire |
|---|---|---|---|---|---|---|---|
| 10 000 | 0,24 s | 0,34 s | 0,13 s | 11 ms | 44 ms | 0,05 s | 109 Mo |
| 50 000 | 0,27 s | 0,45 s | 0,15 s | 11 ms | 39 ms | 0,16 s | 192 Mo |
| 100 000 | 0,34 s | 0,51 s | 0,16 s | 15 ms | 46 ms | 0,66 s | 252 Mo |

- **Dessin de la grille** : quasi constant, puisque seule la page affichée est dessinée.
- **Chronologie** : elle croît avec la taille ; 0,66 s à 100 000 photos reste acceptable.
- **Mesures sans interface** : celles de l'étape 1 (indexation, recherche, statistiques, doublons ; `PERFORMANCES.md`) n'ont pas été refaites. Les étapes 2 à 6 n'ont pas modifié ces calculs.
- **Recherche visuelle** : ses mesures sont dans `ETAPE_5_RECHERCHE_VISUELLE.md` § 5.

## 5. Captures réelles

156 images (séries 3.0.0 et 4.0.0, en 1366 × 768, 1920 × 1080 et 1920 × 1080 à l'échelle 1,5, thèmes clair et sombre), produites sans erreur. Voir `CAPTURES_AVANT_APRES.md`.

## 6. Ce qui n'a pas été testé

- **CI Windows** (CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`)) : compilation, portabilité, tests unitaires, fabrication et essai de l'exécutable réussis ; tests d'interface : `regression_gui` 49/49, `test_gui_v2` 66/67 (D3, A36, corrigé depuis), `test_gui_21` 44/44, `test_accueil` 36/36, `test_gui_v4` 38/38 (pas de LibreOffice sur la machine de CI, donc pas de PDF), fermetures 12/12. Après le correctif A36, la CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) réussit entièrement : `test_gui_v2` 67/67 et les autres suites comme ci-dessus.
- **`test_gui_v2` sous Linux** : 2 exécutions sur 8 ont échoué sur un contrôle, différent à chaque fois (A35) ; les 6 autres font 67/67.
- **Code de sortie de `run_tests.sh`** : toujours 0 (A37) ; les résultats de ce document viennent de la lecture de la sortie.
- **Paquet Debian 4.0.0** : il n'est pas fabriqué. Il le sera avec l'accord de l'auteur.
- **DINOv2 dans l'interface** : `test_gui_v4` utilise l'empreinte intégrée. DINOv2 dans l'interface a été essayé à l'étape 5, par un parcours scripté sous `unshare -rn`, et par l'auteur, qui indexe en ce moment 83 000 photos.
- **Suites d'interface sur la pile Debian pure** (Pillow 11.1) : non relancées. Seules les suites sans interface l'ont été.
