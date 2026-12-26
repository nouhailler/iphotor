# Rapport final — export vidéo d'un voyage (4.1.0)

Date : 26/12/2026. Cahier des charges : `CAHIER_DES_CHARGES_EXPORT_VIDEO.md`, validé le 25/12/2026 avec toutes les réponses proposées.
Statut : **étape 5 faite et commitée le 26/12. Version 4.1.0 publiée le 26/12/2026** à la demande de l'auteur : tag `v4.1.0`, release avec le paquet Debian seul (pas d'archive Windows).

## 1. Les cinq étapes

| Étape | Contenu | Commit | Essai par l'auteur |
|---|---|---|---|
| 1 | Module `iphotorlib/video.py` : plan, composition des images, pilotage d'`ffmpeg`, arrêt, fichier partiel ; `cartefixe` (fond sans tracé, `view`, `coverage`) | `c244d21` | — (module seul) |
| 2 | « Créer la vidéo… » depuis la carte, dialogue, page « Photos de la vidéo », fabrication en arrière-plan, bilan, confirmation en quittant | `fc89192` | paquets `v41etape2` et `v41etape2b` |
| 3 | Vidéo d'un carnet (ordre, textes, légendes, photos écartées) ; diaporama seul et musique ; **zoom visible dans la visionneuse** (demande hors cahier des charges) | `7e411c3` | paquet `v41etape3` |
| 4 | Paquet Debian (`Suggests` : `ffmpeg`, `libreoffice-writer`), recherche d'`ffmpeg` sous Windows, diagnostic, documentation | `ad2ffab` | paquet `v41etape4` |
| 5 | Tests, mesures, vidéo d'exemple réelle, ce rapport, version 4.1.0 | commit de l'étape 5 (26/12) | — |

Deux demandes de l'auteur ont été ajoutées en cours de route :
- la page de choix des photos (étape 2), après des photos « parasites » dans un essai ;
- le zoom visible dans la visionneuse (étape 3).

## 2. Tests

**Nouvelle suite sans interface : `tests/test_video.py`** (21 tests, tous réussis ; le 21e, ajouté après la décision du § 3, vérifie la limite de 8 fils de l'encodeur). Elle vérifie :
- **le plan** :
  - l'ordre des séquences (titre, vue d'ensemble, intertitre, carte du jour, photos, trajet, image de fin) ;
  - les durées : la durée estimée est la somme des séquences moins les fondus, et le nombre d'images vaut durée × cadence ;
  - le diaporama seul, les photos sans coordonnées, « au plus N par arrêt » et les photos écartées (une voisine n'entre pas à leur place) ;
  - l'ordre et les textes du carnet (temps de lecture borné à 8 s), la légende dans le bandeau ;
  - le plan vide et les réglages ramenés dans leurs bornes ;
- **la composition** :
  - la taille de l'image et le bandeau ;
  - l'**attribution OpenStreetMap** dès qu'une tuile sert, sur la carte et sur l'image de fin ;
  - le carton « Photo illisible » ;
- **la fabrication** :
  - MP4 lu par `ffprobe` : H.264, 1280 × 720, nombre d'images égal au plan, durée à une image près, pas de piste son sans musique ;
  - musique de 3 s répétée sur toute la vidéo (AAC) ;
  - **arrêt** : aucun fichier laissé ;
  - **refus d'écrire dans une source** (`check_destination`, `assert_outside`) ;
  - **aucune connexion réseau** : `socket.connect` et `create_connection` sont bloqués pendant tout l'export ;
  - une **erreur d'`ffmpeg`** est rapportée en clair, avec son code et ses dernières lignes ;
- **sans `ffmpeg`** : message clair, aucune exception non prévue, aucun fichier ; les emplacements cherchés sous Windows ;
- la **lecture seule** des photos (`snapshot()` / `diff()`).

Écrire ces tests a révélé un défaut : la sortie d'erreur d'`ffmpeg` n'était jamais refermée (`ResourceWarning`). Il est corrigé dans `render_video`, et la suite passe maintenant avec `-W error::ResourceWarning`.

**Nouvelle suite d'interface : `tests/test_gui_video.py`** (19 vérifications, toutes réussies, dans la vraie application et sur la photothèque de démonstration générée) :

| Parcours | Vérifications |
|---|---|
| A. carte | itinéraire d'un jour et bouton ; fabrication en arrière-plan ; page de choix (photos, vignettes) ; compteur après 3 cases décochées ; vidéo créée sans fichier partiel ; bilan ; MP4 H.264 1280 × 720 ; nombre d'images conforme au plan sans les 3 photos ; réglages et dossier mémorisés |
| B. arrêt | aucun fichier laissé |
| C. carnet | vidéo créée ; ordre du carnet gardé, photo écartée absente ; titre et texte du jour, légende |
| D. thème clair | fond du dialogue clair ; hauteur du dialogue ≤ 740 px |
| E. visionneuse | « Ajusté », pourcentage et vue d'ensemble, retour à « Ajusté » |
| Fin | sources strictement inchangées ; aucune erreur Tk |

**Toutes les suites** ont été lancées le 26/12 sous Debian 13, sur un écran Xephyr de 1600 × 1000, en 404 s. Le script renvoie toujours 0 (anomalie A37) ; chaque ligne de résultat a donc été lue.

| Suite | Résultat |
|---|---|
| `test_lib`, `test_core`, `test_osutil`, `test_design`, `test_v4` | 25, 7, 13 (1 ignoré), 8, 18 OK |
| `test_carnets`, `test_catalogues`, `test_visuel`, **`test_video`** | 12, 17, 13 (1 ignoré), **20** OK |
| `test_photos_versions` | 8 OK |
| Non-régression 1.x, parcours V2, 2.1, accueil | 49/49, 67/67, 44/44, 36/36 |
| Espaces V4, **export vidéo 4.1**, fermetures | 42/42, **19/19**, 12/12 |
| Cohérence de l'index (démo) | cohérent |

`test_video.py` est aussi ajouté à la liste des tests sans interface de la CI Windows. Comme `ffmpeg` n'est pas forcément installé sur la machine de GitHub, les essais de fabrication y seront peut-être ignorés ; le plan, la composition et la recherche d'`ffmpeg` y seront essayés. Cette CI n'a pas encore tourné avec la 4.1 : rien n'est poussé.

## 3. Mesures (§ 10 du cahier des charges)

Script : `tests/mesure_video.py`. Machine de développement : AMD Ryzen AI 7 350, 16 fils, 30 Go de mémoire, Debian 13, `ffmpeg` 7.1.6.

Données d'essai : 60 photos **générées** de 12 Mpx (4000 × 3000) et un faux cache couvrant toutes les cartes (353 tuiles, aucune absente). Plan : 174,9 s, 4 373 images, 78 séquences, 1080p, 25 images/s, 3 s par photo.

| Objectif | Mesure | Verdict |
|---|---|---|
| Composition d'une image 1080p : 40 ms au plus en moyenne | **16,5 ms** en moyenne (médiane 13,7 ms, 95 % sous 33,3 ms, pire 221 ms : ouverture d'une photo) | ✅ |
| Vidéo de 3 min en 1080p25 en moins de 4 min | **92 s** pour 175 s de vidéo (0,53 × la durée), fichier de 13,1 Mo | ✅ |
| Mémoire : moins de 500 Mo en plus de l'application | iphotor (Python) : pic à 445 Mo, soit **+368 Mo** ; `ffmpeg` : pic à 1 150 Mo sans limite, **742 Mo** limité à 8 fils (décision de l'auteur, 26/12), dans son propre processus | ⚠ écart réduit |

**L'écart de mémoire vient d'`ffmpeg`**, plus précisément de l'encodeur `libx264` : il garde des images d'avance et en encode plusieurs à la fois. Sa mémoire grandit avec le nombre de fils, ici 16.

Mesure séparée (20 s de vidéo 1080p, `preset medium`) :

| Fils d'encodage | Pic mémoire | Durée |
|---|---|---|
| automatique (16) | 1 106 Mo | 2,3 s |
| 8 | 719 Mo | 3,5 s |
| 4 | 629 Mo | 4,7 s |

Même à 4 fils, l'objectif n'est pas tenu. La composition étant le facteur limitant (92 s au total), limiter à 8 fils coûte peu de temps.

**Décision de l'auteur (26/12) : limiter `libx264` à 8 fils** (`ENCODER_THREADS`, au plus le nombre de cœurs). Mesure refaite sur le même plan :

| | Sans limite | 8 fils |
|---|---|---|
| Fabrication de 175 s de vidéo 1080p | 92,1 s | 93,5 s |
| Pic mémoire d'`ffmpeg` | 1 150 Mo | **742 Mo** |
| Composition moyenne d'une image | 16,5 ms | 17,1 ms |
| Fichier | 13,1 Mo | 13,2 Mo |

L'écart à l'objectif de 500 Mo demeure, réduit d'un tiers. Il tient à l'encodeur H.264 lui-même.

**Limite de la mesure** : les photos générées sont des dégradés (258 Ko pour 12 Mpx). De vraies photos de 4 à 8 Mo demandent plus de décodage ; la composition moyenne restera sans doute sous l'objectif, mais ce n'est pas mesuré.

## 4. Vidéo d'exemple réelle

`reports/v4.1/exemple/itineraire-demo.mp4` (3,2 Mo).
- Elle a été **fabriquée par l'application elle-même**, depuis la carte (année 2011 de la photothèque de démonstration générée), avec les réglages par défaut sauf la taille (720p, pour le poids du fichier). Les données de la fabrication sont dans `exemple.json`.
- Elle dure 1 min 14 s : 1 850 images, 17 photos, deux journées. Elle a été fabriquée en 17,5 s.
- Les sources sont restées inchangées et il n'y a eu aucune erreur Tk.
- Les images `title.png`, `overview.png`, `daytitle.png`, `daymap.png`, `leg.png`, `photo.png` et `end.png` ont été extraites de la vidéo par `ffmpeg`.

**Regardée** image par image, à raison d'une image par seconde, sur deux planches contact ; elle n'a pas été lue en continu. Tout s'enchaîne comme prévu :
- le titre sur une photo assombrie ;
- la vue d'ensemble, avec le tracé progressif des deux journées ;
- les intertitres ;
- la carte de chaque jour, avec le repère d'arrêt et les trajets ;
- les photos, avec les fondus, le bandeau, les portraits sur fond sombre et le zoom lent ;
- l'image de fin.

Deux points visibles :
- **cartes en fond uni** : le cache de tuiles de l'environnement de test est vide, rien n'est téléchargé, et le dialogue l'annonçait (« 114 tuiles absentes du cache ») ;
- **« Jour 1 » puis « Jour 110 »** : les journées sont numérotées selon le calendrier depuis la première, comme dans les carnets. Un voyage tiré d'une année entière donne donc de grands numéros.

## 5. Critères d'acceptation (§ 14)

| # | Critère | Verdict | Preuve |
|---|---|---|---|
| 1 | MP4 lisible produit depuis la carte et depuis un carnet | ✅ | `test_gui_video` A7 et C1 (`ffprobe`) ; vidéo d'exemple |
| 2 | Ordre de l'itinéraire ou du carnet ; journées, plage horaire, photos écartées respectées | ✅ | `test_video` (séquencement, ordre du carnet, exclusion) ; `test_gui_video` A8 et C2. La plage horaire est transmise depuis la carte (`in_hours`) mais n'est vérifiée par aucune suite automatique |
| 3 | Aucun fichier source modifié ; aucune connexion réseau pendant l'export | ✅ | `snapshot()` / `diff()` dans les deux suites ; `test_aucune_connexion_reseau` |
| 4 | Attribution OpenStreetMap dès qu'une tuile sert | ✅ | `test_attribution_des_qu_une_tuile_sert` |
| 5 | Arrêt sans fichier partiel | ✅ | `test_arret_sans_fichier_partiel` ; `test_gui_video` B1 |
| 6 | Sans `ffmpeg` : message clair, pas de plantage | ✅ | `SansFfmpeg.test_message_clair` ; message d'installation dans l'application (étape 2) |
| 7 | Objectifs du § 10 tenus, ou écart mesuré et expliqué | ✅ avec un écart | Temps tenus largement ; mémoire d'`ffmpeg` au-delà de l'objectif (742 Mo à 8 fils), mesurée et expliquée (§ 3) |
| 8 | Thèmes clair et sombre, HiDPI dans le dialogue | ⚠ en partie | Thèmes vérifiés (`test_gui_video` D1, captures en sombre). Dimensions en `px()` comme le reste de l'application, mais **pas essayé à l'échelle 2** |
| 9 | Toutes les suites existantes réussissent | ✅ | § 2 |

Huit critères remplis, dont un avec un écart expliqué, et un en partie.

## 6. Ce qui reste ouvert

- **Mémoire d'`ffmpeg`** : limitée à 8 fils le 26/12 (742 Mo au lieu de 1 150 Mo) ; toujours au-delà de l'objectif de 500 Mo.
- **Windows** : la CI du 26/12 (commit `739021d`) a réussi entièrement. `test_video` y a passé 14 tests et en a ignoré 6, ceux de la fabrication, car `ffmpeg` est absent de la machine de GitHub. Le diagnostic de l'exécutable l'indique bien (« ffmpeg absent — winget install Gyan.FFmpeg »). La fabrication sous Windows n'est donc **pas encore essayée**.
- **HiDPI** : le dialogue n'a pas été essayé à l'échelle 2.
- **De vraies photos** : pas de mesure sur de gros fichiers, des HEIC ou des RAW ; l'auteur a fait ses essais sur les paquets d'essai.
- **Numérotation des journées** sur une longue période (« Jour 110 ») : c'est la règle des carnets, gardée telle quelle.
- **Anomalies antérieures**, toujours ouvertes : A35 (échecs intermittents de `test_gui_v2`, absents cette fois) et A37 (`run_tests.sh` renvoie toujours 0).
- **Publication** : faite le 26/12 à la demande de l'auteur (tag `v4.1.0`, paquet Debian seul). L'archive Windows n'est pas jointe : elle n'a pas été essayée à la main, et la variable `JOINDRE_ARCHIVE_WINDOWS` n'est pas posée.
