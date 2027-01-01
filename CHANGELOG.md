# Changelog

Toutes les évolutions notables d'iphotor sont consignées ici.
Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions selon
[Semantic Versioning](https://semver.org/lang/fr/).

## [Non publié] — recherche de villes par leurs autres noms (prévue pour la 5.0.1)

Commitée et poussée le 01/01/2027 (`193807c`). Paquet d'essai `5.0.0+villes1` installé et essayé par
l'auteur le 01/01. **La 5.0.1 est prévue pour le 02/01/2027**, à la demande de l'auteur : numéro de
version, date de cette section, `.deb`, étiquette et release restent à faire ce jour-là.

### Ajouté
- **« Chercher une ville »** (fenêtre *Localisation GPS*) trouve aussi une ville par ses **autres noms** :
  « Venise » → *Venice (Venise)*, « Londres », « Anvers », « Mayence », « Aix-la-Chapelle », « Bâle »,
  « Cologne » (Köln d'abord, la plus peuplée). Les noms viennent de la colonne `alternatenames` du fichier
  GeoNames `cities1000` déjà utilisé : aucun fichier ni connexion de plus. GeoNames n'y indique pas la
  langue : sont gardés les noms en alphabet latin avec une majuscule, sans les codes d'aéroport ni les
  translittérations en minuscules ; entre deux graphies (« Bale », « Bâle »), celle qui a ses accents.
  Sur la vraie liste : 289 895 autres noms pour 172 675 villes, base de 17 Mo (8 Mo avant),
  recherche en 25 ms environ.
- Base des villes **version 2** (table `alias`). Une base version 1 reste utilisée telle quelle (noms de
  lieux, recherche par le nom GeoNames) ; la fenêtre propose alors **« Mettre à jour la liste des
  villes… »** (même téléchargement, ≈ 11 Mo, après confirmation).
- Tests : `test_lieux` (11 tests, fichier GeoNames fabriqué, sans réseau) ; `test_gui_write` : 6 contrôles
  de plus (56).

### Documentation
- README, CONTEXT, guide des fonctionnalités et `docs/architecture/GPS_GEOTAGGING.md` : recherche par
  les autres noms, taille du téléchargement (≈ 11 Mo) et de la base (≈ 17 Mo).
- 01/01/2027 au soir : README, CONTEXT et CHANGELOG remis à jour avant la 5.0.1 (état du projet,
  reste à faire complet, préparation de la version).

### Vérifications
- Faites le 01/01 : `test_lieux` 11/11, `test_gui_write` 56/56, `test_gpxsync` 51/51,
  `test_gui_gpx` 34/34, `regression_gui` 49/49, suites sans interface (`test_v4`, `test_lib`,
  `test_core`, `test_design`, `test_write_gps`) ; recherches sur la vraie liste GeoNames.
- Pas encore faites : la suite complète (`tests/run_tests.sh`) n'a pas été relancée depuis la 5.0.0.
- CI Windows du 01/01 sur `193807c` : **en échec** sur un contrôle de `test_gui_v2` (« aucune erreur
  Tk pendant les parcours » : une fonction de `StudioWindow` appelée sans son événement). Ce code n'a
  pas changé depuis la 5.0.0, dont la CI réussissait : probablement intermittent (comme le 25/12), à
  vérifier avant la 5.0.1.

### Limites
- Les villes restent affichées sous leur nom GeoNames, suivi de l'autre nom trouvé ; les régions et les
  noms de lieux du panneau ne changent pas (la langue des autres noms n'est pas connue).
- La base se met à jour par un nouveau téléchargement complet ; l'ancienne reste utilisée jusqu'à la
  fin. Une base version 1 ne trouve pas « Venise » tant qu'elle n'est pas mise à jour.

## [5.0.0] — 2026-12-30 — mode WRITE : coordonnées GPS des JPEG

Publiée le 30/12/2026 : étiquette `v5.0.0`, release avec `iphotor_5.0.0_all.deb` seul
(SHA-256 `a86d4d032ede04570d3647c8d0e9184bef308aca731e5a4491263cb05dd73033`) ; pas d'archive Windows.

En bref :
- **coordonnées GPS** (latitude, longitude, altitude sur demande) écrites dans les **JPEG d'un dossier
  exploré**, sur demande : une photo (« Localisation GPS »), une sélection (bouton « GPS ») ou un
  **parcours GPX** enregistré pendant la prise de vue (*Outils › Géolocaliser avec un parcours GPX…*) ;
- chaque fois : prévisualisation, confirmation, **sauvegarde vérifiée** (SHA-256), écriture dans un
  nouveau fichier, **vérification complète** (rien d'autre ne change, pixels compris), date conservée,
  **restauration exacte** ;
- *Outils › Historique des modifications* ; reprise des opérations interrompues ;
- les bibliothèques iPhoto / Photos, les autres formats, les liens et les sauvegardes restent en
  lecture seule ; ExifTool 13 ou plus (`libimage-exiftool-perl`) est nécessaire au seul mode WRITE ;
- tests et documents : `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md`.

Le détail, étape par étape :


Cahier des charges : `reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md` ; audit et plan (phase 0, le
29/12/2026) : `docs/audit/`. Décisions de l'auteur :
- JPEG du mode dossier seulement, bibliothèques iPhoto / Photos jamais touchées ;
- sauvegarde vérifiée, dans un dossier choisi par disque ;
- date de modification conservée ;
- géocodage par Nominatim, remplacé le 29/12 à l'étape 4 par une recherche de villes **hors ligne**
  (GeoNames) : la politique d'usage de Nominatim ne convient pas ;
- Linux seulement ;
- tests à la fin.

### Ajouté (étape 1, paquet d'essai `5.0.0~v5etape1`)
- Paquet `iphotorlib/ecriture/`, **seul code autorisé à modifier une photo**, qui n'écrit encore rien :
  - `autorisation` : contrôles du plan, § 3. Mode dossier seulement, fichier sous la racine
    ouverte, aucun lien symbolique ni lien physique, aucune bibliothèque Apple parmi les parents,
    propriétaire, droits, disque inscriptible, JPEG reconnu par son contenu, empreinte
    (périphérique, inode, taille, date à la nanoseconde, SHA-256) ;
  - `exiftool` : présence, version 13 au moins, lecture sans shell avec délai ;
  - `gps` : validation, conversion décimal ⇄ DMS, saisie française ;
  - `journal` : `~/.local/share/iphotor/ecriture/journal.sqlite3`, statuts du cahier et refus ;
  - `service` : `inspect_writable_file` (jeton aléatoire gardé par le service, valable 30 min),
    `preview_gps_change`, `get_write_history`.
- Fenêtre EXIF : bouton **« Localisation GPS… »**. Il vérifie le fichier et dit s'il pourra être
  modifié, ou pourquoi il reste en lecture seule (coordonnées actuelles, format, empreinte, version
  d'ExifTool).
- *Aide › Diagnostic* : ExifTool annoncé comme nécessaire au mode WRITE.

### Ajouté (étape 2, paquet d'essai `5.0.0~v5etape2`)
- `iphotorlib/ecriture/sauvegarde` : sauvegarde et restauration (plan, § 4).
  - **Un dossier de sauvegarde par disque**, demandé à la première sauvegarde puis retenu
    (`Settings.write_backup_dirs`). Il doit être sur le même disque que la photo, hors du dossier
    ouvert, hors des bibliothèques Apple et des sources consultées, et réservé aux sauvegardes :
    un dossier vide, sinon iphotor y crée « Sauvegardes iphotor » après confirmation. Un marqueur
    `.iphotor-sauvegardes` le désigne : rien de ce qu'il contient n'est jamais modifiable, même
    si les réglages sont perdus.
  - `<dossier>/AAAA/MM/<opération>/original.jpg` et `manifeste.json` : empreinte, taille, dates à
    la nanoseconde, droits, métadonnées lues par ExifTool, restaurations. Copie dans un fichier
    nouveau, `fsync`, renommage, puis relecture et comparaison du SHA-256. En cas d'échec, iphotor
    supprime ce qu'il vient de créer, et seulement cela. Place libre vérifiée. Dossiers en 700,
    fichiers en 600. Aucune sauvegarde n'est supprimée.
  - Restauration :
    - elle vérifie d'abord que la sauvegarde est intacte et compare le fichier actuel à la
      sauvegarde (avertissement s'il a changé) ;
    - elle demande une confirmation explicite ;
    - elle copie la sauvegarde dans un temporaire du même dossier, avec les droits et la date
      d'origine, puis fait `os.replace` ;
    - elle contrôle que le SHA-256 final est égal à celui de l'original.

    Elle est refusée si le fichier a changé entre la vérification et le remplacement.
- `service` : `check_backup_root`, `adopt_backup_root`, `create_backup`, `backups_of`,
  `plan_restore`, `restore_original` (confirmation obligatoire), tous journalisés.
- Fenêtre « Localisation GPS » : dossier de sauvegarde du disque, sauvegardes de ce fichier, boutons
  **« Créer une sauvegarde »** et **« Restaurer… »**. Les coordonnées ne sont pas encore modifiables
  (étape 3).

### Ajouté (étape 3, paquet d'essai `5.0.0~v5etape3`)
- **Écriture des coordonnées GPS dans l'original** : `service.write_gps_metadata`, exige une
  confirmation. Dans l'ordre :
  1. tous les contrôles sont refaits, et l'empreinte complète doit être celle de l'inspection ;
  2. une sauvegarde vérifiée est faite ;
  3. ExifTool écrit un **fichier temporaire** (`-o`, sans jamais ouvrir l'original en écriture) ;
  4. le temporaire est vérifié ;
  5. l'empreinte de l'original est recontrôlée ;
  6. le temporaire reçoit les droits et la date de modification d'origine, puis `fsync` ;
  7. `os.replace` le substitue à l'original ;
  8. une vérification finale compare l'original remplacé à sa sauvegarde.

  Statuts : `PENDING`, `BACKUP_CREATED`, `WRITING`, `VERIFIED`. Un échec avant le remplacement
  donne `FAILED`, l'original étant intact ; après, `RECOVERY_REQUIRED`. Le manifeste note l'état
  écrit (`after`).
- `iphotorlib/ecriture/verification` contrôle le fichier écrit :
  - coordonnées relues par **ExifTool et Pillow** ;
  - **toutes les autres métadonnées identiques**. Liste blanche : champs GPS écrits et champs
    composites. Sont aussi admis, s'ils étaient absents : `GPSVersionID` et, pour un JPEG sans
    EXIF, les quatre champs obligatoires de l'IFD0 ;
  - segments JPEG hors EXIF et **flux compressé** identiques octet pour octet ;
  - **pixels décodés**, dimensions et profil ICC identiques.
- `exiftool.write_gps` : seules les coordonnées validées sont transmises, en arguments séparés.
- Cache des métadonnées : `MetadataIndex.refresh_one` relit la photo **après une écriture ou une
  restauration**, puisque la date conservée laisse la signature `taille:mtime` inchangée
  (constat C5). Les empreintes et le lieu nommé sont recalculés.
- Fenêtre « Localisation GPS » refaite :
  - position actuelle ;
  - champs latitude et longitude, en décimal ou en degrés-minutes-secondes ; altitude facultative ;
  - **carte** (tuiles OpenStreetMap en cache) : un clic place la nouvelle position, le marqueur
    peut glisser, la molette zoome, la position actuelle apparaît en gris ;
  - **prévisualisation obligatoire** : nouvelle position, champs modifiés, « Le fichier original
    sera modifié » et « Une copie de sauvegarde sera créée dans … ». Toute modification
    l'annule ;
  - **« Enregistrer dans l'original… »** : demande le dossier de sauvegarde la première fois, puis
    une confirmation, et annonce le résultat de la vérification ;
  - « Restaurer… ».

  Le bouton « Créer une sauvegarde » de l'étape 2 disparaît : la sauvegarde fait partie de
  l'enregistrement.

### Corrigé et ajouté après l'essai de l'auteur (paquet d'essai `5.0.0~v5etape3.1`)
- **Écriture refusée sur un vrai JPEG d'appareil photo** (Nikon, 29/12) : « champ modifié sans
  raison : IFD1:ThumbnailOffset ; PreviewIFD:PreviewImageStart ». En réécrivant le bloc EXIF,
  ExifTool déplace la vignette et l'aperçu incorporés : leur **position** change, pas leur
  contenu. La vérification admet désormais ces pointeurs (`ThumbnailOffset`, `PreviewImageStart`,
  `JpgFromRawStart`, `OtherImageStart`, `MPImageStart`), à une condition : l'image pointée, dans
  le même groupe, doit être relue **identique octet pour octet**. `exiftool.embedded_images`
  donne l'empreinte de chaque image incorporée (vignette, aperçus, images MPF). Une image
  incorporée modifiée, ou un pointeur déplacé sans image vérifiée, reste refusé. L'original
  n'avait pas été modifié ; la sauvegarde faite avant l'échec est gardée.
- **Carte** :
  - boutons **+ et −** sur la carte, double-clic (zoom avant de deux niveaux) et touches + et − ;
    le niveau de zoom est affiché ;
  - les **autres photos du dossier déjà géolocalisées** (d'après le cache des métadonnées)
    apparaissent en petits ronds ; bouton « Photos du dossier » pour les cadrer ;
  - pour une photo sans coordonnées, la carte s'ouvre **sur la photo géolocalisée du dossier
    prise le plus près dans le temps**, et le dit.
- Coller « 45.8992, 6.1294 » (copié depuis un site de cartes) ou « 45,8992 ; 6,1294 » dans un des
  deux champs remplit la latitude et la longitude.
- **Dossier de sauvegarde créé depuis iphotor** : nouvelle fenêtre « Dossier de sauvegarde ».
  iphotor propose de créer « Sauvegardes iphotor » à la racine du disque externe de la photo, ou
  dans le dossier personnel s'il est sur le même disque, ou à côté du dossier ouvert. Le premier
  emplacement qui convient est proposé ; rien n'est créé sans « Créer ce dossier ». L'emplacement
  est vérifié pendant la saisie, et on peut choisir un autre dossier ou reprendre un dossier
  existant (vide, ou déjà un dossier de sauvegarde). Bouton **« Dossier de sauvegarde… »** dans
  la fenêtre « Localisation GPS » pour le changer ensuite. `sauvegarde.suggest_parent`,
  `service.suggest_backup_parent`.

### Ajouté après le second essai de l'auteur (paquet d'essai `5.0.0~v5etape3.2`)
- **Mémoire de la carte** : la vue (centre et zoom) est retenue d'une ouverture à l'autre
  (réglage `gps_map_view`). Une photo sans coordonnées ni voisine géolocalisée ouvre la carte sur
  la dernière vue ; une photo géolocalisée garde le zoom de la dernière vue s'il est plus fort.
- **Dernière position enregistrée** retenue (réglage `gps_last`) : bouton « Reprendre la dernière
  position », avec ses coordonnées et le nom de la photo, pour géolocaliser à la suite les photos
  d'un même lieu.
- **Trois étapes affichées et confirmées** dans la colonne de gauche :
  - ① *Choisir la nouvelle position* : « ✓ Position choisie : … » en vert dès qu'un clic sur la
    carte ou une saisie est lisible ; sinon le problème, en rouge ;
  - ② *Valider la position* : bouton « Valider cette position » (l'ancienne prévisualisation), qui
    affiche « ✓ Position validée » et les champs qui seront modifiés ;
  - ③ *Enregistrer dans le fichier* : le bouton « Enregistrer dans l'original… » est ici, avec
    « Prêt » ou ce qui manque. Toute modification annule la validation, et le dit.
- Après un enregistrement ou une restauration, la fenêtre rouverte affiche en tête la
  **confirmation** (« ✓ Coordonnées enregistrées dans le fichier et vérifiées le … »), et la
  position actuelle relue dans le fichier.

### Ajouté après le troisième essai de l'auteur (paquet d'essai `5.0.0~v5etape3.3`)
- **Bouton « Localisation GPS… » dans la visionneuse** : dans le panneau d'informations (touche I),
  au-dessus de « Toutes les informations EXIF… », pour les photos du mode dossier (vidéos exclues).
- **Dernière position proposée par défaut** : une photo sans coordonnées ouvre la fenêtre avec la
  dernière position enregistrée déjà choisie (« ✓ Position choisie ») et la carte centrée dessus ;
  il reste à la valider (②) et à l'enregistrer (③). Sans dernière position, la carte s'ouvre
  comme avant (photo voisine, puis dernière vue).
- **Localisation GPS de la sélection** : bouton **« GPS »** dans la barre de sélection multiple
  (mode dossier seulement ; Ctrl+clic, Maj+clic, sélection de la page ou de la vue). Une fenêtre
  « Localisation GPS de la sélection » applique la même position à toutes les photos, au plus 500 :
  - chaque fichier est inspecté (lecture seule) et la liste dit lequel est prêt, déjà géolocalisé ou
    refusé, et pourquoi ;
  - la dernière position enregistrée est proposée par défaut ; mêmes trois temps confirmés à
    l'écran ; l'option « Ne pas modifier les photos qui ont déjà des coordonnées GPS » est cochée ;
  - « Enregistrer dans N originaux… » : une confirmation, puis chaque photo, une par une, suit le
    chemin d'une photo seule (sauvegarde vérifiée, écriture, vérification complète, date
    conservée) ; un échec ne touche que son fichier ; « Arrêter » arrête après la photo en cours ;
  - l'état de chaque photo s'affiche (« ✓ Écrite et vérifiée » ou le motif), puis un bilan. La
    restauration reste photo par photo.
- Après une écriture ou une restauration, la visionneuse relit le fichier et les vignettes montrent
  leur pastille GPS sans attendre.

### Ajouté après le quatrième essai de l'auteur (paquet d'essai `5.0.0~v5etape3.4`)
- **Raccourcis clavier affichés sur les pages** :
  - grille (bibliothèque et dossier) : sous la légende des vignettes, une ligne « Au clavier » —
    Ctrl+clic, Maj+clic, Ctrl+A, Échap, Espace, F T N I M B, Page préc. / suiv. — et un lien
    « Tous les raccourcis… » ; la légende s'appelle désormais « Légende des vignettes et raccourcis
    clavier » (Affichage, Réglages) ;
  - visionneuse : ligne de raccourcis sous la photo ;
  - carte : zoom à la molette, au double-clic ou aux touches + / −, Échap ;
  - catalogue : Alt+↑ / Alt+↓, Suppr ; note : Ctrl+Entrée, Échap ; diaporama : F ajouté ;
  - *Aide › Raccourcis clavier* complété : sélection, pages, historique, nuages, zoom de la
    visionneuse, carte, diaporama, catalogue, note.
- **« Tout désélectionner (Échap) »** : bouton avec son texte dans la barre de sélection (la croix
  seule passait inaperçue) ; « Désélectionner » quand la fenêtre est étroite.
- **Carte : itinéraire, vidéo et carnet visibles d'emblée** : sans « Itinéraire » coché, une rangée
  propose « Afficher l'itinéraire », « ▶ Lecture », « Parcours… », « Créer la vidéo… » et « Créer le
  carnet… » ; un clic coche l'itinéraire puis lance l'action. Utile surtout en mode dossier, où la
  carte s'ouvre sans itinéraire.

### Ajouté (étape 4, paquet d'essai `5.0.0~v5etape4`)
- **« Chercher une ville »** au-dessus de la carte des fenêtres « Localisation GPS » (photo seule
  et sélection), **sans connexion** : dans la liste des villes GeoNames du cache d'iphotor (villes
  de plus de 1 000 habitants, déjà utilisée pour les noms de lieux). Sans accents ni majuscules ;
  « st » vaut « saint » ; « Paris, France » ou « Paris, Texas » pour préciser ; nom exact, puis début
  du nom, puis la population. Clic sur un résultat : carte centrée sur la ville ; double-clic (ou
  Entrée) : son centre devient la position choisie, à valider comme tout choix. Entrée lance la
  recherche, ↓ passe aux résultats, Échap les ferme. Si la liste n'est pas installée, iphotor
  propose de la télécharger (≈ 10 Mo, une fois). `lieux.Gazetteer.search`, `lieux.normalize`.
- **Décision de l'auteur (29/12)** : pas de recherche d'adresse en ligne. Relue avant l'étape 4,
  la politique d'usage de Nominatim demande que l'OSMF puisse couper le service d'une application
  « sans mise à jour du logiciel », ce qui demanderait un interrupteur à distance. Limite : la
  liste ne connaît que les villes, sous un seul nom (souvent local ou anglais : « Geneva »).
- Téléchargement des noms de lieux partagé entre la carte et les fenêtres GPS
  (`MainWindow.install_places`, `MainWindow.gazetteer`).
- Fenêtre « Localisation GPS » un peu plus grande (1000 × 740).
- Refus revérifiés à l'écran : PNG, PNG nommé `.jpg` (contenu examiné), faux JPEG, lien
  symbolique, JPEG dans une bibliothèque Apple ouverte comme dossier, photo hors mode dossier.

### Ajouté (étape 5, paquet d'essai `5.0.0~v5etape5`)
- **Historique des modifications** (*Outils › Historique des modifications…*, `WriteHistoryWindow`) :
  date, opération, fichier, statut, valeurs avant et après, sauvegarde ; détail (champs, message,
  sauvegarde, étapes au double-clic) ; « Restaurer l'original… » de l'opération choisie ; refus
  montrés sur demande. Historique d'un fichier depuis la visionneuse et depuis « Localisation
  GPS… » (bouton « Historique… »).
- **Fiche de la photo** (panneau d'informations de la visionneuse) : date de modification,
  opération, champs, avant, après, statut de vérification, sauvegarde, restauration possible ;
  bouton « Historique des modifications… ».
- **Reprise au démarrage** (`iphotorlib/ecriture/historique.py`) : une opération restée
  `PENDING`, `BACKUP_CREATED` ou `WRITING` alors que son programme n'existe plus (le journal note
  désormais le processus et l'identifiant du démarrage) passe en `RECOVERY_REQUIRED`. Chaque
  fichier est relu (SHA-256 comparés à la sauvegarde et à l'état écrit) :
  - état prouvé → classée seule (original intact → `FAILED` ; écriture déjà vérifiée →
    `VERIFIED` ; restauration faite → `RESTORED`), et dit dans la fenêtre ;
  - sinon, fenêtre **« Opérations à vérifier »** : « Vérifier et valider »
    (`WriteService.validate_interrupted`, même vérification qu'après une écriture),
    « Restaurer l'original… », « Ranger le fichier temporaire » (déplacé à côté de la
    sauvegarde, rien n'est supprimé), « Plus tard » ;
  - barre d'état : « N opérations à vérifier », cliquable.
- Restauration possible depuis l'historique ou la reprise **sans ouvrir le dossier** de la photo
  (`WriteService.recovery_context`) ; bibliothèques consultées, bibliothèques Apple et
  sauvegardes restent refusées.
- **Barre d'état** : « Lecture seule · sauf GPS sur demande » en mode dossier sur un disque
  inscriptible (inchangé ailleurs) ; elle se met à jour dès que le dossier est chargé. La fenêtre
  « Lecture seule » décrit la seule exception, le journal et les dossiers de sauvegarde ; la
  fenêtre EXIF ne dit plus « jamais modifiées ».

### Ajouté — étape 6 : tests, documentation et rapport final (paquet d'essai `5.0.0~v5etape6`)
- **Tests du mode WRITE**, ExifTool réel, JPEG générés (aucune photo privée) :
  - `tests/test_write_gps.py` (45 tests, sans interface) : fonctionnels, intégrité de 7 variantes de
    JPEG (vignette, orientation, ICC, MakerNotes, XMP, IPTC, sans EXIF, gris, progressif), sécurité,
    **coupures réelles** (`SIGKILL` à trois moments), **disque plein réel** (tmpfs de 3 Mo dans un
    espace de noms utilisateur), disque en lecture seule, formats, séparation READ ONLY / WRITE ;
  - `tests/test_gui_write.py` (50 contrôles) : une photo, recherche de villes hors ligne, une sélection,
    reprise, historique, fiche, restauration ;
  - `tests/test_gpxsync.py` (51), `tests/test_gui_gpx.py` (34), `tests/test_gui_gpx_ecriture.py` (28) :
    géolocalisation par un parcours GPX ;
  - ajoutés à `tests/run_tests.sh`.
- **Documentation** (cahier, § 10 et § 12) : `docs/architecture/` (`READ_ONLY_WRITE`,
  `WRITE_SERVICE`, `BACKUP_AND_RESTORE`, `GPS_GEOTAGGING`), `docs/security/WRITE_SECURITY.md`,
  `docs/testing/` (`WRITE_TEST_PLAN`, `WRITE_TEST_RESULTS`), `docs/compatibility/IMAGE_FORMATS.md`,
  `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md` (matrice à quatre états) ; README.

### Corrigé — défauts trouvés par les tests de l'étape 6
- Un JPEG nommé `.png`, `.jfif` ou sans extension était accepté par l'inspection, puis refusé par
  ExifTool à l'écriture (original intact). La fenêtre GPX l'annonçait « À enregistrer ». Il est
  maintenant refusé dès l'inspection, avec « Renommez-le en .jpg » (`autorisation.JPEG_EXTENSIONS`).
- Une modification de l'original **pendant** l'écriture était bien refusée, mais signalée comme
  « vérification en échec ». L'empreinte de l'original est maintenant contrôlée avant la
  vérification du fichier écrit : le message dit « fichier modifié ».
- `tests/test_design.py` échouait depuis l'étape 4 : dans la recherche de villes, une ville s'appelait
  `c`, nom que le test réserve aux palettes de couleurs. Variable renommée `city` ; test inchangé.

### Ajouté — géolocalisation par un parcours GPX, étape C (paquet d'essai `5.0.0~v5gpxC`)
- **Enregistrement dans les photos**, dans la fenêtre « Géolocaliser avec un parcours GPX », en
  trois temps :
  - ① réglages ;
  - ② « Valider ces positions » : chaque fichier est inspecté par le service d'écriture, sans rien
    écrire ; les refus sont motivés ligne par ligne ;
  - ③ « Enregistrer dans les originaux… » : après confirmation, une photo après l'autre, avec
    `WriteService.write_gps_metadata` (sauvegarde vérifiée, écriture de sa propre position,
    vérification complète, date conservée). « Arrêter » s'arrête après la photo en cours ;
    500 photos au plus par passage.
  - Les photos déjà géolocalisées sont laissées telles quelles par défaut. L'altitude du parcours
    est écrite seulement sur demande. Seuls les JPEG du dossier sont modifiés.
  - Tout changement de réglage après la validation l'annule.
- `WriteService.write_gps_metadata(origin=…)` : origine de la position notée au journal et au
  manifeste (parcours, méthode, écart, fuseau, décalage). L'historique affiche
  « Coordonnées GPS (parcours GPX) » et une ligne « Origine », comme la fiche de la visionneuse.
- `pump_generator` : avancement d'une suite d'écritures en arrière-plan, commun avec la
  localisation d'une sélection.

### Ajouté — géolocalisation par un parcours GPX, étape B (paquet d'essai `5.0.0~v5gpxB`)
- Fenêtre **« Géolocaliser avec un parcours GPX »** (`GpxGeotagWindow`), en mode dossier :
  *Outils › Géolocaliser avec un parcours GPX…* (photos du dossier) et bouton « GPX » de la barre
  de sélection (photos sélectionnées). **Aperçu en lecture seule** : rien n'est écrit.
  - Parcours : nom, nombre de points et de segments, heures de début et de fin ; le dernier GPX
    est repris (`Settings.gpx_last`).
  - Réglages recalculés aussitôt : fuseau, décalage de l'appareil, décalage noté par l'appareil,
    tolérances ; retenus à la fermeture (`Settings.gpx_opts`). Conseil de décalage, avec
    « Appliquer ce décalage ».
  - Tableau : fichier, prise de vue, méthode, position proposée (avec l'altitude du GPX), écart,
    remarque (déjà localisée, pas un JPEG, décalage noté par l'appareil).
  - Carte (`GpxTrackMap`, tirée de la carte de « Localisation GPS ») : parcours en vert, ronds bleus
    (interpolée) et orange (point le plus proche) ; un clic sur une ligne ou sur un rond relie les
    deux, sans placer de point.
- `gpxsync` : `read_photo` et cache des en-têtes (recalcul sans relire les fichiers), `outline`
  (parcours allégé pour l'affichage), `ZONE_CHOICES`.

### Ajouté — géolocalisation par un parcours GPX, étape A (paquet d'essai `5.0.0~v5gpxA`)
- Demande de l'auteur du 30/12 : donner une latitude et une longitude à chaque photo d'un dossier
  d'après un parcours GPX enregistré pendant la prise de vue. Plan en trois étapes : A (calcul,
  lecture seule), B (écran avec tableau et carte, lecture seule), C (enregistrement par le service
  d'écriture de la V5).
- `iphotorlib/gpxsync.py` (sans Tk, **lecture seule**) :
  - lecture du GPX 1.0 / 1.1 (traces `trk/trkseg/trkpt` et itinéraires `rte/rtept`) ; points sans
    heure ignorés et comptés ; fichiers avec `DOCTYPE` ou `ENTITY`, de plus de 200 Mo, ou qui ne sont
    pas un GPX refusés ;
  - heure des photos : `DateTimeOriginal` (sinon `DateTimeDigitized`) et ses fractions de seconde ;
    décalage noté par l'appareil (`OffsetTimeOriginal`) en priorité, sinon fuseau
    « Europe/Paris » avec l'heure d'été ; **décalage de l'appareil** réglable ; heure en double ou
    inexistante (changements d'heure) signalée, pas tranchée ;
  - position : interpolée entre deux points d'un même segment séparés de 5 min au plus ; sinon
    point le plus proche à 2 min au plus ; sinon « hors parcours ». Jamais d'interpolation d'un
    segment à l'autre ;
  - conseil quand un décalage d'une ou deux heures localise nettement plus de photos (appareil resté
    à l'heure d'hiver, par exemple).
- Essai en ligne de commande, sans interface et sans rien écrire (ni photo, ni cache, ni réglage) :
  `iphotor --gpx PARCOURS.gpx DOSSIER [--decalage -1:00:00] [--fuseau Europe/Paris]`.

### Ajouté — commentaire des photos dans la vidéo (paquet d'essai `5.0.0~v5etape4.1`)
- Demande de l'auteur du 29/12 : dans « Photos de la vidéo », une **zone de texte libre sous
  chaque photo** pour la commenter. Le commentaire s'écrit **en bas de la photo** dans la vidéo :
  texte blanc centré dans un cadre sombre arrondi, au-dessus du bandeau (date, lieu), quatre lignes
  au plus ; la vignette de carte remonte au-dessus. `Renderer._with_comment`.
- Une photo commentée reste à l'écran le temps de lire le commentaire (0,3 s par mot + 1,5 s,
  plafonné, jamais moins que la durée par photo choisie). `video.comment_seconds`,
  `make_plan(comments=…)`.
- Les commentaires sont gardés à chaque frappe (y compris après *Retour*) et d'une vidéo à
  l'autre, dans les données d'iphotor (`commentaires-video.json`, écriture atomique) ; jamais dans
  les photos. Tab / Maj+Tab passent d'une photo à l'autre.

## [Non publié] — 2026-12-28 — bilan de la série 4.1 et suite de tests complète

Aucun changement du programme : documentation, tests et vérification seulement, sans nouvelle
version.

### Corrigé (tests)
- Les suites d'interface n'ouvrent plus les fichiers exportés : `tests/gui_harness.py` remplace
  `osutil.open_external` et `osutil.open_video` par des fonctions qui notent la cible (`OPENED`)
  sans rien lancer. Auparavant, `xdg-open` ouvrait le navigateur par défaut de l'utilisateur
  (Firefox, avec son profil) sur des dossiers temporaires aussitôt effacés (« Fichier
  introuvable »). `test_gui_21` vérifie en plus que l'ouverture de la galerie est bien demandée
  (45 contrôles au lieu de 44). Vérifié le 28/12 avec un faux `xdg-open` qui note chaque appel :
  aucun appel, aucun navigateur lancé ; `test_gui_21` 45/45, `test_gui_v4` 42/42,
  `test_gui_video` 19/19, non-régression 49/49.

### Vérifié
- **Suite complète sur la 4.1.5** (`sh tests/run_tests.sh` sous Xephyr 1600 × 1000, Debian 13,
  328 s, chaque ligne lue, aucun « ÉCHEC ») : `test_lib` 25, `test_core` 7, `test_osutil` 13
  (1 ignoré), `test_design` 8, `test_v4` 21, `test_carnets` 12, `test_catalogues` 17, `test_visuel`
  13 (1 ignoré), `test_video` 38, `test_parcours` 4, `test_photos_versions` 8 ; interface :
  non-régression 49/49, parcours V2 67/67, 2.1 44/44, accueil 36/36, espaces V4 42/42, export vidéo
  19/19, fermetures 12/12 ; index de démonstration cohérent. Les 4.1.2 à 4.1.5 n'avaient été
  vérifiées que par des tests ciblés.
- CI Windows : réussie sur `main` et sur chaque étiquette, de `v4.1.2` à `v4.1.5`.

### Documentation
- README : tableau d'ensemble de la série 4.1, icônes propres à chaque version, tests et état du
  projet mis à jour, prochaines étapes en bref.
- CONTEXT : commits des 4.1.2 à 4.1.5, origine de ces versions (faites dans d'autres sessions, avec
  un autre assistant), résultats des tests du 28/12 et liste complète de ce qui reste à faire
  (§ 8.11).

### Limites connues (relevées le 28/12, rien de corrigé)
- Les nouveautés 4.1.2 à 4.1.5 (*Préparer les tuiles…*, *Contexte Wikipédia…*, choix du zoom,
  sablier) n'ont pas de suite d'interface dans le dépôt : `test_gui_video` ne les touche pas.
- La diapo cite l'article Wikipédia et son URL, sans nommer la licence du texte (CC BY-SA 4.0).
- Le choix « 17 » du zoom des cartes et le préchargement de tuiles sont à confronter à la politique
  d'usage des tuiles d'OpenStreetMap.

## [4.1.5] — 2026-12-28 — sablier du bouton « Créer la vidéo… »

### Ajouté
- Le bouton **« Créer la vidéo… »** affiche un petit sablier et se désactive pendant les réglages et la
  fabrication, pour signaler que l’application traite la demande et éviter les lancements multiples.
  L’icône et l’état normal sont restaurés à la fin, à l’annulation ou en cas d’erreur, y compris si la
  fenêtre de carte a été fermée puis recréée.

## [4.1.4] — 2026-12-28 — vignette de parcours sur les photos

### Ajouté
- Vidéo : en mode **Carte et photos**, chaque photo porte en bas à droite une petite carte du parcours
  du jour, avec un repère à sa position GPS réelle. La vignette réutilise la carte du jour déjà préparée,
  sans téléchargement pendant l’export ; les photos sans GPS conservent le parcours sans repère inventé.
  L’attribution OpenStreetMap reste visible. Aucune vignette en mode diaporama seul.

## [4.1.3] — 2026-12-27 — contexte Wikipédia, zoom des cartes et préchargement allégé

### Ajouté
- Vidéo : choix mémorisable du **zoom maximal des cartes** dans le dialogue de vidéo — automatique
  (16 maximum), 15, 16 ou 17 — pour arbitrer entre nombre de tuiles, temps de téléchargement et netteté.
- Vidéo : bouton **« Contexte Wikipédia… »** sur la première diapo. Le nom du lieu est saisi ou corrigé
  avant l’envoi à `fr.wikipedia.org`, avec confirmation ; un court extrait français est relu avant
  insertion, puis mis en cache local. La diapo affiche le texte et l’URL de l’article à la place de la
  période redondante. Aucune coordonnée GPS n’est envoyée et l’export du MP4 reste hors ligne.

### Modifié
- Préchargement des tuiles : réutilisation des tuiles moins détaillées déjà en cache via `upscale`,
  puis téléchargement seulement des tuiles encore inutilisables. La durée du MP4 est distinguée du
  temps de téléchargement, qui dépend du réseau.

## [4.1.2] — 2026-12-27 — préparation des tuiles de la vidéo

### Ajouté
- Vidéo : bouton **« Préparer les tuiles… »** dans le dialogue de création. Il calcule les tuiles
  exactes de la vue d'ensemble et des journées, demande confirmation, télécharge seulement les
  manquantes (deux connexions au maximum, annulation possible, limite de 1 000 tuiles) puis
  recalcule les tuiles absentes. L'export vidéo lui-même reste hors ligne.

## [4.1.1] — 2026-12-26 — vidéo affinée, parcours GPX / KML / KMZ, mini-carte EXIF

Demandes de l'auteur après ses essais de la 4.1.0, essayées sur les paquets `4.1.0+v411essai1` et
`4.1.0+v411essai2`. Toujours en lecture seule : un export est un nouveau fichier à l'emplacement
choisi, rien n'est téléchargé ni envoyé.

### Modifié
- Vidéo : l'option « Ajouter les photos sans coordonnées prises ces jours-là » est décochée par
  défaut. Cochée, elle faisait entrer des photos prises ailleurs le même jour.
- Vidéo d'un carnet : le texte de présentation du carnet s'affiche sous le titre, la période et les
  chiffres de l'image de titre (au plus 6 lignes), qui dure alors le temps de le lire (au plus 8 s de
  plus).
- Vidéo : les cartes gardent leur zoom détaillé (le trajet d'une photo à l'autre reste lisible) ;
  une tuile absente du cache est remplacée par la partie agrandie d'une tuile moins détaillée qui s'y
  trouve (jusqu'à quatre niveaux au-dessus). Les cartes en fond uni deviennent rares ; rien n'est
  téléchargé. Les cartes figées des carnets et catalogues ne changent pas. (Un premier essai, qui
  baissait le zoom au niveau présent dans le cache, rendait les déplacements indécelables : abandonné.)
- Vidéo : l'image de titre annonce le nombre exact de photos de la vidéo (photos décochées et limite
  par arrêt exclues), ses journées, sa période et sa distance ; la photo de fond en fait partie.
- Vidéo : avant l'image de fin, le parcours complet sur la carte du voyage, sans les points des
  arrêts (4 s).

### Ajouté
- Carte : **Parcours…** enregistre le parcours des jours affichés en GPX, KML ou KMZ : un tracé
  par journée (heure de chaque point), les arrêts en points de passage ; ni photo ni chemin de
  fichier. Nouveau fichier à l'emplacement choisi, refusé dans une source (`iphotorlib/parcours.py`).
- Carte, classement par *Lieux* : une ville photographiée plusieurs jours se déplie en ses journées ;
  un clic trace l'itinéraire de ce seul jour.
- Fenêtre EXIF : mini-carte du point GPS (vue locale détaillée, encart régional avec un cadre qui
  situe la vue), tirée du cache des tuiles seulement ; un clic ouvre la carte autour de la photo.
- Tests : `tests/test_parcours.py` (4 tests : GPX, KML et KMZ valides et complets, aucun chemin de
  photo, nouveau fichier seul, refus d'écrire dans une source) ; `tests/test_video.py` passe à
  27 tests (nombre de photos annoncé, parcours final, texte de présentation, tuile agrandie,
  mini-carte). Les deux suites sont aussi dans la CI Windows.

### Limites connues
- Une tuile agrandie depuis un niveau moins détaillé est floue ; zoomer une fois sur la journée dans
  la carte d'iphotor met les tuiles nettes en cache.
- Une ville photographiée un seul jour ne se déplie pas en journées (elle correspond déjà à ce jour).
- Le parcours exporté relie les photos dans l'ordre : ce n'est pas une trace GPS enregistrée.
- Mini-carte EXIF en fond uni si la zone n'a jamais été affichée dans la carte.

## [4.1.0] — 2026-12-26 — vidéo d'un voyage

Développée d'après `reports/v4.1/CAHIER_DES_CHARGES_EXPORT_VIDEO.md` (validé le 25/12/2026), en
5 étapes validées une à une avec des paquets d'essai `4.0.0+v41etapeN`. Aucune écriture dans les
sources, rien de téléchargé ni d'envoyé. Rapport final : `reports/v4.1/RAPPORT_FINAL.md` (8 critères
d'acceptation sur 9 remplis, dont un avec un écart expliqué ; 1 en partie : HiDPI pas essayé à
l'échelle 2).

### Ajouté
- **Vidéo d'un itinéraire** (étapes 1 et 2) : *Créer la vidéo…* dans la barre de l'itinéraire de la
  carte. Titre, carte du voyage, intertitres des journées, carte du jour qui avance d'arrêt en arrêt,
  photos avec zoom lent et bandeau (date, heure, lieu), image de fin avec l'attribution
  OpenStreetMap. MP4 H.264 en 1080p ou 720p, fabriqué par `ffmpeg` à partir d'images composées par
  Pillow (`iphotorlib/video.py`). Cartes faites des seules tuiles en cache.
- **Choix des photos** (étape 2) : page « Photos de la vidéo », dans l'ordre de la vidéo, une case
  cochée sous chaque photo.
- Fabrication en arrière-plan avec progression, temps restant et *Annuler* (aucun fichier laissé) ;
  bilan avec *Ouvrir la vidéo* ; confirmation en quittant iphotor pendant une fabrication.
- **Vidéo d'un carnet de voyage** (étape 3) : *Exporter… › Vidéo (MP4)…* ; ordre du carnet, titres
  et textes des journées dans les intertitres, légendes, photos écartées absentes.
- Mode « Diaporama seul » et musique facultative (répétée, fondu final).
- **Zoom visible dans la visionneuse** (demande de l'auteur) : boutons − / niveau / + et vue
  d'ensemble cliquable de la photo zoomée ; *Ouvrir avec l'application par défaut* reste.
- *Aide › Diagnostic* : LibreOffice et ffmpeg.
- **Tests** (étape 5) : `tests/test_video.py` (21 tests sans interface : plan, durées, composition,
  attribution, MP4 lu par ffprobe, musique, arrêt, refus d'écrire dans une source, aucune connexion
  réseau, erreur d'ffmpeg, absence d'ffmpeg) ; `tests/test_gui_video.py` (19 vérifications dans
  l'application) ; mesures `tests/mesure_video.py` ; vidéo d'exemple fabriquée par l'application sur
  la photothèque de démonstration (`reports/v4.1/exemple/`).

### Modifié
- Paquet Debian (étape 4) : `ffmpeg` et `libreoffice-writer` en `Suggests`.
- Windows (étape 4) : `ffmpeg` est cherché aussi à côté d'`iphotor.exe`, dans `C:\ffmpeg\bin` et
  dans les dossiers de winget, Chocolatey et Scoop. Le message d'installation propose
  `winget install Gyan.FFmpeg`.

### Corrigé
- Export vidéo : la sortie d'erreur d'ffmpeg est refermée à la fin de la fabrication (fuite signalée
  par les tests).

- Export vidéo : l'encodeur libx264 est limité à 8 fils. En 1080p, sur 16 fils, le pic mémoire
  d'ffmpeg passe de 1,1 Go à 742 Mo, pour un temps de fabrication à peine plus long (93,5 s au lieu
  de 92,1 s pour 3 min de vidéo).

### Limites connues
- Mémoire d'ffmpeg en 1080p : pic de 742 Mo, au-delà de l'objectif de 500 Mo ; iphotor lui-même reste
  à +368 Mo. Mesures dans le rapport final.
- Fabrication de la vidéo pas encore essayée sous Windows : ffmpeg est absent de la machine de la CI.

## [4.0.0] — 2026-12-25 — V4 « espaces photographiques »

Développement de la V4 demandé par l'auteur le 24/12/2026 (cahier des charges :
`reports/v4/CAHIER_DES_CHARGES_V4.md`), en 8 étapes (0 à 7) validées une à une, avec des paquets
d'essai `3.0.0+v4etapeN`. Aucune écriture dans les sources, aucune suppression de photo, aucune photo
envoyée. Rapport final : `reports/v4/RAPPORT_FINAL.md` (46 critères d'acceptation sur 47 remplis,
1 en partie) ; suivi complet dans `reports/v4/`.

### Ajouté
- **Licence MIT** (étape 6) : fichier `LICENSE` (`Copyright (c) 2026 contact@swinux.ch`), badge et
  section *Licence* du README, *Aide › À propos* ; paquet Debian : `copyright` DEP-5 (`License: MIT`)
  et `LICENSE` dans `/usr/share/doc/iphotor/` ; archive Windows : `LICENSE.txt` et
  `LICENCES-TIERS.txt`. Les ressources tierces (DINOv2 Apache 2.0, OpenStreetMap ODbL, GeoNames
  CC BY 4.0…) gardent leurs conditions.
- **Étape 0** : audit initial, matrice des fonctionnalités, architecture cible, plan, dépendances et
  licences (`reports/v4/`).
- **Collections intelligentes** (étape 2) : groupes ET / OU imbriqués (3 niveaux) ; champs pays,
  région, ville, latitude, longitude (zone GPS), fabricant d'objectif, flash, programme d'exposition ;
  compte des photos en direct ; *Dupliquer…* ; lieux nommés calculés localement (`photo_place`).
- **Explorateur EXIF** (étape 2, *Outils › Explorateur EXIF*) : appareils, objectifs, focales,
  ouvertures, ISO, vitesses, flash, avec leur couverture réelle ; évolution par année ; comparaison
  de deux valeurs ; *Voir les photos*.
- **Carnets de voyages** (étape 3, *Outils › Carnets de voyages…*) : journées numérotées selon le
  calendrier, arrêts, distances à vol d'oiseau, récits, légendes, photos écartées ou réordonnées ;
  cartes figées tirées des seules tuiles en cache ; aperçu ; export **HTML, ODT, Word (DOCX), PDF**
  (PDF par LibreOffice s'il est installé) ; copies sans EXIF ni GPS ; base `projets.sqlite3`.
- **Moteur de documents** `iphotorlib/documents/` sans dépendance (bibliothèque standard et Pillow).
- **Catalogues** (étape 4, *Outils › Catalogues…*, nouveau groupe PUBLICATION) : 6 modèles
  (classique, éditorial, chronologique, géographique, voyage, technique), 13 champs au choix,
  couverture, numérotation des photos et des pages, portrait ou paysage, pied de page, aperçu tiré
  du même document que l'export.
- **Carte par journées** (étape 4) : *Classer par : Journées* (année › mois › jour avec les villes),
  itinéraire et photos d'un jour, **plage horaire** dans la journée, *Créer le carnet…* depuis la carte.
- **« 1 photo par page (grande) »** dans les carnets : photo centrée verticalement, marges réduites
  (1,5 cm en haut et en bas, 1 cm sur les côtés).
- **Recherche visuelle locale** (étape 5, *Outils › Recherche visuelle…*, clic droit › *Photos
  ressemblantes…*) : désactivée par défaut ; empreinte intégrée (Pillow seul) ou **DINOv2**
  facultatif (numpy + onnxruntime, modèle de 24 Mo téléchargé une fois, SHA-256 vérifiée) ; index
  séparé `visuel.sqlite3`, en arrière-plan, interruptible et reprenable ; recherche depuis une photo
  ou une image du disque ; pourcentage de similarité et appréciation ; suppression de l'index seul.
- Tests sans interface : `test_v4.py`, `test_carnets.py`, `test_catalogues.py`, `test_visuel.py` ;
  banc `fermeture_gui.py` ; démonstrations `demo_carnets.py`, `demo_catalogues.py`, `demo_visuel.py`
  (images générées, aucune photo réelle) ; mesures `mesure_visuel.py`.

### Modifié
- **Stabilisation de la V3** (étape 1) : fenêtres secondaires sur un modèle commun (`StudioWindow`,
  taille mémorisée, Échap) ; statistiques avec barre de filtres et couverture des champs EXIF ;
  doublons (filtre de niveau, planche-contact, comparaison) ; chronologie (jours de prise de vue,
  période voisine, « Voir les N photos ») ; option « Tuiles nettes » en HiDPI ; taille et vidage du
  cache des tuiles dans Réglages.
- *Albums intelligents* devient **Collections intelligentes** (données inchangées).
- Métadonnées : schéma 3 (flash, programme, fabricant d'objectif), migration **sans perte** et
  relecture progressive.
- Diagnostic : numpy et onnxruntime signalés comme facultatifs. Paquet Debian : sous-paquets
  `iphotorlib/*/` copiés ; `python3-numpy`, `python3-onnxruntime` en *Suggests*.
- CI Windows : un échec de suite fait échouer le workflow (A25).
- **Documentation** (étape 6) : guide des fonctionnalités complété (carte et statistiques réécrites ;
  panneau, grille, historiques, hors ligne, visionneuse, nuages, ajouts V4, licence) ; dépendances et
  licences réécrites (`reports/v4/DEPENDANCES_ET_LICENCES.md`) ; installation Debian (modules
  facultatifs) et Windows (lancement par Python en attendant l'archive) ; description du paquet
  Debian (Photos 1 à 10, V4, MIT).
- Accueil : la plateforme Windows n'annonce plus un exécutable qui n'est pas encore publié.
- **Audit final** (étape 7) : nouvelle suite d'interface `tests/test_gui_v4.py` (42 contrôles : panneau,
  collections, EXIF, carnet et ses 4 exports, carte par journées, catalogue et ses 4 exports,
  recherche visuelle, lecture seule) ; captures réelles 3.0.0 et 4.0.0 (`reports/v4/captures/`,
  outil `reports/v4/outils/capturer_v4.py`) ; exemples de documents exportés (`reports/v4/exemples/`) ;
  rapports finaux.
- **Recherche visuelle sur l'onnxruntime de Debian** (étape 7) : le modèle DINOv2 int8 ne s'ouvre pas
  avec onnxruntime 1.21 (`ConvInteger`). iphotor télécharge et choisit alors automatiquement la
  variante uint8 du même modèle (empreinte SHA-256 vérifiée), avec son propre index (`dinov2-u8`).
  L'int8 reste préférée quand elle fonctionne : un index déjà construit reste valable.
- CI Windows : l'exécutable est fabriqué et essayé **avant** les tests d'interface, qui ont leur propre
  limite de temps (25 min) ; l'archive n'est jointe à une release que si tout réussit.

### Corrigé
- A5 : fabrication de l'exécutable Windows (module inscrit dans `sys.modules`) — confirmée par la CI du 25/12
  (exécutable fabriqué et essayé) ; archive pas encore annoncée.
- A36 : chemins enregistrés avec des « \ » (photothèque de démonstration générée sous Windows) rattachés à
  l'emplacement réel de la bibliothèque ; le contrôle D3 de `test_gui_v2` échouait sous Windows.
- A6 : la section des collections intelligentes ne se rouvre plus à chaque modification.
- A23, A24 : tests d'interface périmés réparés sans affaiblissement.
- « Itinéraire de la vue » sans effet depuis la chronologie.
- Test d'interface `test_gui_v2` bloqué après « B7 » (dialogue renommé « Collection intelligente ») :
  cause de l'arrêt de la CI Windows au bout de 40 min. Le banc d'essai signale désormais un dialogue
  attendu qui n'arrive pas au lieu de rester bloqué.
- `perf_gui.py` : mesure des vignettes faussée par le défilement continu (pagination forcée).
- Statistiques : la légende « partie foncée : photos géolocalisées » était fausse en thème sombre
  (« partie grise »).
- Onglets des fenêtres Catalogues et Nuages presque illisibles en thème sombre (styles d'onglets du thème).

### Problèmes connus
- Recherche visuelle : l'empreinte intégrée est **très approximative** sur une vraie photothèque
  (essai de l'auteur, 83 000 photos) ; la pertinence de DINOv2 n'est mesurée que sur un jeu
  synthétique ; pas de recherche par mots ; sous Windows, empreinte intégrée seulement.
- onnxruntime de Debian : environ 570 lignes « Schema error » sur la sortie d'erreur à l'ouverture du
  modèle (défaut du paquet, sans effet) ; un index DINOv2 int8 n'est pas réutilisé par la variante uint8.
- Informations des photos figées à l'ajout dans un carnet ou un catalogue.
- Pas d'archive Windows jointe : la CI Windows la fabrique, l'essaie et réussit toutes les suites depuis le
  correctif A36, mais elle n'a pas encore été essayée à la main. L'envoi automatique de l'archive à une
  release attend la variable de dépôt `JOINDRE_ARCHIVE_WINDOWS` = `oui`.
- `test_gui_v2` échoue parfois sur un contrôle sous Linux (A35) ; `run_tests.sh` renvoie toujours 0 (A37).
- Images de `docs/captures/` encore en 2.x (une série réelle 4.0.0 est dans `reports/v4/captures/`).

## [3.0.0] — 2026-12-24

### V3 « Photo Library Studio »

Refonte graphique demandée par l'auteur le 24/12 (cahier des charges en 13 parties), en 7 étapes
validées une à une sur des paquets d'essai. Toutes les fonctions de la 2.17.0 sont conservées ;
aucune écriture dans les sources, aucune suppression de photo, aucun nouvel accès Internet. Détail
dans `reports/v3/` (matrice des fonctionnalités : `MATRICE_FONCTIONNALITES.md`).

#### Ajouté
- **Audit** (`reports/v3/ETAT_INITIAL.md`, `AUDIT_FONCTIONNEL.md`, `AUDIT_DESIGN.md`), **cahier des
  charges** et **design system** (`CAHIER_DES_CHARGES_V3.md`, `DESIGN_SYSTEM.md`).
- `iphotorlib/design.py` : **Photo Library Studio Design System** (palettes, typographie,
  espacements, rayons, contraste WCAG) ; `tests/test_design.py` (8 tests).
- Outil de captures réelles `reports/v3/outils/capturer_v3.py` ; 42 captures « avant » de la 2.17.0.

#### Modifié
- **Thème sombre « Studio »** (`#151922`, `#222B38`, accent `#4B9BE8`, accent secondaire
  `#42BFA0`) ; c'est le thème par défaut **au premier lancement** (un thème déjà choisi est gardé).
- Contraste : boutons principaux `#2F78C8`, erreur sur surface `#F08A8F`, contour des champs
  `#6A7B93` ; thème clair : boutons principaux `#3672CF` (blanc 4,4 → 4,7).
- Typographie : plus aucun texte en 8 pt ; titre de vue 15 pt, titres 18 pt.
- HiDPI : marges et marges internes des styles mises à l'échelle (`px()`).
- 66 couleurs écrites en dur remplacées par des rôles du design system (carte, diaporama,
  comparaison, visionneuse, pastilles) ; info-bulles sur surface sombre.
- Paquet Debian : `fonts-inter` recommandé.

#### Écran principal (étape 3)
- **Barre supérieure** : indicateur de la source active (nom, pastille verte « branchée » ou orange
  « débranchée », clic : détail de la lecture seule) ; portée de la recherche dans un menu du champ
  (« Partout ▾ » / « Album ▾ ») ; bouton **⚙ Réglages** (thème, panneau, barre d'outils, grille, cache).
- **Panneau latéral** : intitulés de groupe EXPLORER, ORGANISATION, EMPLACEMENTS, COLLECTIONS, ANALYSE,
  CARTOGRAPHIE (HISTORIQUES et COLLECTIONS en mode Collections) ; lanceurs *Statistiques*, *Doublons*,
  *Comparaison*, *Carte*, *Itinéraire de la vue*, *Albums virtuels et panier* ; rubrique active marquée
  d'une barre d'accent ; **repli en colonne d'icônes** (bouton, *Affichage*, **F9**, choix mémorisé).
- **Barre d'outils** en quatre groupes (Consultation, Organisation, Analyse, Partage), **contextuelle**
  (commandes sans objet masquées selon le mode) ; bouton **Plus (⋯)** pour les commandes moins
  fréquentes.
- **Grille** : **en-têtes de mois** (ou d'année) quand les photos se suivent dans l'ordre
  chronologique (réglable : *Affichage › En-têtes de mois dans la grille*) ; vignettes sans cadre au
  repos.
- **Barre d'état** : disponibilité de la source, nombre de photos de la vue (et page), panier
  (cliquable), sélection, taille des vignettes, lecture seule.
- HiDPI : toutes les icônes de l'interface suivent l'échelle de l'écran.
- Outil de captures : taille réelle de l'écran vérifiée ; séries 1920 × 1080 refaites (les séries de
  l'étape 2 annoncées en 1920 × 1080 et 2560 × 1600 faisaient en réalité 1536 × 928).

#### Accueil (étape 4)
- **Tableau de bord** en tête de l'accueil : source ouverte et son état, « Votre photothèque,
  autrement. », **photo du jour** (une vraie photo de vos favoris ou de vos photos récentes, prise
  dans le cache des vignettes ; clic : visionneuse), **chiffres** (photos, albums, événements,
  favoris ; en mode dossier : photos, dossiers, favoris, tags) repris du panneau latéral, **accès
  rapides** (Toutes les photos, Chronologie, Recherche avancée, Statistiques, Carte, Doublons, Albums,
  Historiques), **photos récentes** et **sources récentes** (état de chacune, clic pour l'ouvrir).
- La présentation d'iphotor (avantages, fonctionnalités, formats, confidentialité, plateformes)
  reste accessible plus bas, sous *Découvrir iphotor*.
- Panneau : *Événements* et *Tags* se déplient comme *Albums* depuis la colonne d'icônes et l'accueil.

#### Visionneuse (étape 5)
- **Entièrement sombre**, dans les deux thèmes (palette `VIEWER` du design system).
- **Barre supérieure discrète** posée sur la photo (‹ ›, position, nom, actions en icônes avec
  info-bulles, ✕), qui **s'efface après 2 s** sans mouvement de souris.
- Nouveaux boutons **Diaporama** (à partir de la photo affichée) et **Rotation** (affichage seulement).
- **Panneau d'informations escamotable** à droite (touche **I**) : appareil, objectif, focale,
  ouverture, vitesse, ISO, dimensions, format, GPS, lieu, emplacement ; seulement les champs
  réellement lus ; *Toutes les informations EXIF…* ouvre la fenêtre complète. Choix mémorisé.
- Pourcentage de zoom affiché en bas à droite.

#### Modules secondaires (étape 6)
- **Boîtes de message aux couleurs du thème** (information, alerte, erreur, questions) à la place
  des boîtes du système : mêmes textes, mêmes réponses, modales.
- Nouvelle fenêtre **Réglages** (⚙ › *Réglages…*, *Édition › Réglages…*, **Ctrl+,**) : apparence,
  grille, mode dossier, visionneuse, diaporama, carte, cache ; les menus gardent leurs cases.
- HiDPI : pastilles des vignettes et boutons de la visionneuse à l'échelle de l'écran ; légende des
  pastilles sans chevauchement.

#### Tests (étape 7)
- Tests périmés depuis les versions 2.10 à 2.15 réparés, sans retirer de vérification : format des
  statistiques (`test_lib`, `test_gui_v2`), barre d'outils à 11 commandes et espion de la carte
  (`test_gui_21`), album dans un dossier d'albums, pagination choisie explicitement (`regression_gui`).
- `reports/v3/MATRICE_FONCTIONNALITES.md` : chaque fonction, avant et après la V3, et sa vérification.

#### Corrigé
- Carte : barre de défilement horizontale claire en thème sombre (A15) ; case « Fond de carte »
  coupée à 1366 px (A16).
- Erreur `main thread is not in main loop` possible à la fermeture (A19) : nettoyage mémoire fait par
  le fil principal (correctif non confirmé : à surveiller).
- Accueil en thème sombre affiché aux couleurs du thème clair (titre illisible, capture absente)
  quand le thème avait changé pendant qu'il était caché.

#### Problèmes connus
- Tests d'interface faits par l'auteur sur les paquets d'essai des étapes 3 à 7 ; les suites
  d'interface automatiques n'ont pas été relancées après la réparation des tests périmés.
- Captures « après » et mesure du temps de dessin de la grille non faites ; erreur intermittente à
  la fermeture (A19) : correctif non confirmé.
- Carte : tuiles de 256 px à toutes les échelles (petites en HiDPI).
- Disposition des statistiques, doublons, recherche avancée et chronologie non retravaillée.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

### Documentation (après la 2.17.0, aucun changement du programme)
- **README** : nouveautés regroupées par version (2.16–2.17, 2.15, 2.13–2.14, 2.9–2.12), tableau
  comparatif des deux historiques, nouvelle section *🕘 Historiques* (sources, dates, clic selon que
  la source est branchée ou non, ordres de grandeur), tableau complet des **raccourcis clavier**
  (fenêtre, vignette, visionneuse, carte, diaporama), en-tête *Ouvrir ▾* décrit à la place des anciens
  boutons, grille du mode dossier à jour (défilement continu), changements depuis la dernière visite,
  cache complet (`instantanes/`, `metadata.sqlite3` des dossiers, `lieux/`, `tuiles/`, tailles),
  lecture seule des historiques et de la rotation, messages des historiques et de la carte hors ligne,
  état des tests au 23 décembre.
- **CONTEXT** : récit des versions 2.7 à 2.17, procédure complète d'une demande et d'une publication,
  connexions réseau autorisées (tuiles OpenStreetMap, GeoNames), architecture à jour (historiques,
  `OfflineThumbPreparer`, nuages, `tiles`, `lieux`, `osutil`), règles des historiques et des menus
  contextuels, ordres de grandeur, **vue d'ensemble du reste à faire** (§ 8.0), liste de vérification
  de l'historique des dossiers, tests à écrire pour chaque version 2.7 à 2.17, cause de l'échec
  Windows confirmée, **demandes de l'auteur pas encore faites** (§ 8.8).
- **État des versions** aligné entre README et CONTEXT : 2.13.0 et 2.15.0 marquées essayées par
  l'auteur (leurs retours ont donné la 2.14.0 et la 2.15.1), 2.15.1 utilisée sans remarque.

## [2.17.0] — 2026-12-23

Demande de l'auteur : le même historique pour les dossiers.

### Ajouté
- **Historique des dossiers** (*Ouvrir ▾*, *Fichier*, Ctrl+Maj+H, *Collections › Historique des
  dossiers*) : réunion des listes d'images de tous les dossiers déjà ouverts (instantanés gardés
  dans le cache à chaque visite), récentes d'abord (date EXIF si connue, sinon date du fichier),
  une entrée par année ; dossier parent sous chaque vignette. Vignettes du cache du mode dossier :
  visibles disque débranché.
- Clic : l'image si son fichier est accessible ; sinon le dossier et son emplacement, avec l'offre de
  l'ouvrir (ou « déplacé, renommé ou supprimé » si le dossier est là mais pas le fichier). Clic droit :
  *Ouvrir son dossier* ; sur l'entrée : *Relire l'historique*.

### Modifié
- Les instantanés de dossier gardent aussi la date exacte de chaque fichier (clé du cache des
  vignettes) ; pour les anciens instantanés, elle est relue sur le disque quand il est branché.
- L'entrée de l'historique des bibliothèques s'appelle *Historique des bibliothèques*.
- 495 904 images (instantanés de l'auteur) se chargent en 1,4 s ; les photos ne sont fabriquées
  qu'à l'affichage.

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- Historique des dossiers, disque débranché : les vignettes des dossiers visités avant la 2.17
  ne sont retrouvées qu'après une nouvelle visite (date exacte des fichiers non gardée jusque-là).
- Pas de regroupement par dossier ni de filtre par bibliothèque dans les historiques.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.16.0] — 2026-12-23

Demande de l'auteur : un historique de toutes les vignettes de toutes les bibliothèques ouvertes,
classé par date.

### Ajouté
- **Historique** (*Ouvrir ▾*, *Fichier*, Ctrl+H, *Collections › Historique*) : toutes les photos
  de toutes les bibliothèques déjà indexées (index locaux d'iphotor, lecture seule), récentes
  d'abord ; une entrée par année et *Sans date* ; nom de la bibliothèque sous chaque vignette,
  dans la bulle et dans la barre d'état. Vignettes prises dans le cache de chaque bibliothèque :
  elles s'affichent aussi disque débranché.
- Clic sur une vignette : la photo s'ouvre si sa bibliothèque est accessible ; sinon, message
  donnant le nom et l'emplacement de la bibliothèque, avec l'offre de l'ouvrir.
- Clic droit sur une photo de l'historique : *Ouvrir sa bibliothèque* ; sur l'entrée
  *Historique* : *Relire l'historique* (bibliothèques ouvertes depuis).

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- L'historique ne contient pas les dossiers ouverts en mode *Explorer un dossier* ; pas de filtre
  par bibliothèque.
- Disque débranché : seules les vignettes déjà en cache s'affichent.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.15.1] — 2026-12-23

Retour sur la 2.15 : sens des pastilles inconnu ; les menus *Ouvrir ▾* et *Audit ▾* ne se
refermaient plus.

### Corrigé
- Les menus *Ouvrir ▾*, *Audit ▾* et *⋯* (fichiers introuvables), ainsi que les menus du clic
  droit, se referment de nouveau d'un clic ailleurs : la capture de la souris était relâchée juste
  après leur ouverture.

### Ajouté
- **Légende des pastilles** au-dessus de la grille : chaque pastille réelle avec son sens (case,
  sélectionnée, cœur, favori, 📍 M, géolocalisée, format, note, Espace) ; *Masquer ×* ou
  *Affichage › Légende des pastilles des vignettes*.
- Au survol d'une pastille cliquable (case, cœur, 📍 M), la barre d'état dit ce qu'elle fait.

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- Pas de rotation dans la grille (R seulement dans la visionneuse) ; pas de pastille RAW+JPG en
  mode dossier.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.15.0] — 2026-12-23

Retour sur l'écran principal (capture de la recherche « Cáceres ») : en-tête chargé, pagination,
légendes répétées, raccourcis peu visibles, touche M à faire connaître.

### Modifié
- **En-tête allégé** : *Ouvrir ▾* remplace *Ouvrir une bibliothèque…* et *Ouvrir un dossier…*
  (avec les bibliothèques récentes) ; *Audit ▾* remplace *Doublons*, *Comparer* et *Analyser*
  (plus *Fichiers introuvables* et *Retrouver…*).
- **Défilement continu par défaut** (une seule fois : le réglage reste modifiable dans
  *Affichage*) ; pastille de position (mois, année, rang) pendant le défilement ; vignettes
  préchargées autour de la zone visible.
- **Légendes allégées** : une légende ou une date identique pour toute la vue n'est plus répétée
  sous chaque vignette, mais indiquée une fois sous le titre (« Toutes les photos : … ») ; les
  cartes sont plus basses d'autant.
- Pastilles déplacées : format et GPS en bas à gauche, sélection en haut à gauche ; le bandeau
  « Fichier introuvable » passe au milieu de la vignette.

### Ajouté
- Pastilles **RAW** et **RAW+JPG** (original RAW avec version JPEG) ; **épingle** pour une photo
  géolocalisée (index des métadonnées ou base Photos).
- **Au survol** d'une vignette : case de sélection, cœur favori cliquable, pastille **📍 M**
  (photos proches sur la carte) ; la barre d'état et la bulle rappellent M, Espace et F.
- **Espace** : la photo survolée en plein écran (Espace ou Échap pour revenir). Visionneuse :
  **R** tourne l'affichage d'un quart de tour (fichier non modifié), **F11** plein écran.
- **Compteur du panier** sur le bouton *Panier* de la barre d'outils.
- **Fichiers introuvables** en bas du panneau : nombre (vérifié en arrière-plan à l'ouverture),
  *Afficher*, *Retrouver…* (recherche par nom, et par taille si elle est connue, dans un dossier ou
  un disque choisi ; résultat dans un album virtuel « Retrouvés — … »), *⋯* (revérifier, copier la
  liste).
- **Lecture seule expliquée** : raison dans la barre d'état (par conception, disque verrouillé,
  sans droit d'écriture), détail au clic ; pas d'interrupteur, faute de mode écriture.
- Aide *Raccourcis clavier* complétée (N, B, M, Espace, R, F11).

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- Pas de rotation dans la grille (R seulement dans la visionneuse) ; pas de pastille RAW+JPG en
  mode dossier.
- Pas d'action « Nettoyer » : iphotor ne modifie jamais une bibliothèque.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.14.0] — 2026-12-23

Retour sur la 2.13 : l'itinéraire dans une ville faisait un « plat de spaghettis ».

### Modifié
- **Itinéraire nettoyé** :
  - le trajet relie des **arrêts** (photos à moins de 50 m et 30 min l'une de l'autre) au lieu de
    chaque photo ; case *Arrêts* pour revenir au tracé brut ;
  - **détail selon le zoom** : en dessous du zoom 12, arrêts fusionnés à l'échelle d'une ville
    (1,5 km) et pas de flèches ; flèches plus espacées entre 12 et 14 ;
  - **chevrons** espacés régulièrement (tous les 160 à 240 px) au lieu de flèches sur les segments ;
  - segments qui sortent du cadre en **pointillés très fins** ; liaisons entre jours seulement dans le
    cadre et quand tous les jours sont affichés ;
  - résumé : jours, photos, arrêts, distance **entre arrêts**, « dans la sélection » si la carte est
    limitée à un lieu.
- **Groupes plus discrets** : ardoise / indigo (ou couleur du jour avec l'itinéraire), rayon borné
  (12 à 22 points), liseré blanc fin, nombre en petits caractères ; plus de grands cercles rouges (la
  sélection est un simple anneau) ; **fusion des cercles qui se chevauchent** ; une photo seule est un
  petit point plein, sans chiffre.
- **Fond de carte atténué** (case *atténué*, activée par défaut) : tuiles désaturées et éclaircies.
- La **bulle de vignettes** s'ouvre dans le coin haut de la carte opposé au groupe, sans cacher les
  groupes voisins.

### Ajouté
- **Puces J1…Jn** sous les filtres (couleur du jour, date, nombre de photos) : un clic isole ce jour
  (trajet, groupes, résumé ; la carte se cadre dessus), *Tous* les rétablit ; au-delà de 20 jours, une
  liste déroulante. Les étiquettes J1, J2… du bandeau et les repères de la carte font de même.
- Interrupteurs **Lignes**, **Flèches**, **Groupes**, **Arrêts**.
- **Lecture** du voyage : le trajet avance photo par photo (0,7 s), la carte suit, la photo en cours
  est entourée et encadrée dans le bandeau, sa date et son lieu s'affichent en bas.
- **Survol croisé** : survoler une vignette du bandeau montre sa position sur la carte ; survoler un
  groupe encadre ses vignettes dans le bandeau (et y fait défiler).

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- Vitesse de lecture fixe (0,7 s par photo).
- L'itinéraire relie les photos à vol d'oiseau : ce n'est pas une trace GPS réelle.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.13.0] — 2026-12-23

### Ajouté
- **Itinéraire sur la carte** (case *Itinéraire*) : les photos datées sont reliées dans l'ordre de
  prise de vue, une étape par jour ; trait en pointillés d'une couleur par jour, flèches de sens,
  repère numéroté au début de chaque jour (J1, J2…), carré noir à l'arrivée, pointillés fins entre
  deux jours. En haut à droite : nombre de jours, distance à vol d'oiseau, dates de début et de fin.
  Clic sur un repère : les photos de ce jour (l'itinéraire entier reste affiché).
- L'itinéraire porte sur la **sélection** (groupe cliqué, pays, région ou ville de la liste, photos
  proches) ou, sans sélection, sur toute la carte filtrée (période, vue) ; 30 000 photos au plus.
- **Outils › Itinéraire de la vue affichée** : l'itinéraire d'un album, d'un événement ou d'un
  résultat de recherche.
- Bandeau de vignettes rangé **par jour** (J1 20/03, J2 21/03…) quand l'itinéraire est affiché.

### Modifié
- **Période au jour près** : les champs *du* / *au* acceptent une année (2012), un mois (03/2012) ou
  un jour (20/03/2012), au clavier (Entrée) ou dans la liste des années.
- *Toute la carte* efface aussi la sélection.

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- L'itinéraire relie les photos à vol d'oiseau : ce n'est pas une trace GPS réelle.
- Noms des régions en anglais ou en langue locale (GeoNames).
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.12.0] — 2026-12-23

### Ajouté
- **Noms de lieux** sur la carte (retour : « les coordonnées ne me servent à rien ») : la liste de
  gauche devient un **accordéon pays › région › ville**, trié par nombre de photos ; un clic sur un
  pays, une région ou une ville cadre la carte et montre ses photos. Les groupes, le bandeau, la bulle,
  le titre « Lieu : … » de la grille et le survol (« Près de Peschici (Apulia, Italie) ») utilisent ces
  noms ; les coordonnées ne s'affichent plus (sauf *Copier les coordonnées*).
- Source : **GeoNames** (villes de plus de 1 000 habitants, régions, pays ; CC BY 4.0), téléchargé
  **une seule fois** à la demande (bouton dans la carte, ≈ 10 Mo) puis réduit dans
  `~/.cache/photoexplorer_iphoto/lieux/lieux.sqlite3`. La recherche est locale : aucune coordonnée de
  photo n'est envoyée. Lieu d'une photo = ville la plus proche à moins de 40 km ; au-delà, « Lieux
  isolés ». Pays en français ; régions sous leur nom GeoNames (souvent en anglais).
- **Retour sur la carte après une photo** : à la fermeture de la visionneuse ouverte depuis la carte,
  la carte zoome sur l'emplacement de la dernière photo vue, la montre en vignette avec son nom, sa
  date et son lieu, et indique combien d'autres photos sont à moins de 1 km (dont le même jour) ; un
  clic sur cette vignette affiche ces photos proches.

### Modifié
- Le choix *Liste par* (zone, secteur, lieu) disparaît une fois les noms de lieux installés.

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- Noms des régions en anglais ou en langue locale (GeoNames), pas en français.
- Près d'une frontière, la ville la plus proche peut être dans le pays voisin.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.11.0] — 2026-12-23

### Ajouté
- **Photos proches sur la carte** (touche **M** dans la grille et la visionneuse, menu de la photo,
  bouton de la fenêtre *Informations*) : la carte se centre sur la photo, trace le cercle de recherche
  et ne garde que les photos à moins de **1 km** (100 m à 50 km) prises à **± 7 jours** (± 1 jour à
  ± 1 an, ou **toutes les années** pour voir l'évolution d'un lieu) ; réglages gardés. Coordonnées :
  index des métadonnées, base Photos, ou lecture de l'EXIF du fichier si la photo n'est pas encore
  analysée. La date utilisée est celle de la prise de vue (EXIF), à défaut celle de l'index.
- **Retour à la carte** : dans la grille, le titre « Lieu : … » affiché par *Afficher les photos dans
  la grille* se clique et rouvre la carte sur ce lieu.
- **Outils › Vue affichée sur la carte** : seulement les photos de l'album, de l'événement ou du
  résultat affiché.
- Carte : **filtre de période** (de telle année à telle année), **couleurs selon l'année** (légende),
  bulle et bandeau dans l'ordre chronologique avec les dates, **vignettes rangées par année** sous la
  carte ; nombre de photos affichées.

### Modifié
- Une seule fenêtre de carte : la rouvrir la ramène au premier plan.
- Fenêtre *Informations* : « Voir sur une carte » devient *Photos proches sur la carte* ; le lien vers
  OpenStreetMap demande confirmation (les coordonnées partent vers le site).

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- La balise GPSDateStamp n'est pas conservée : la date de prise de vue EXIF la remplace.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.10.0] — 2026-12-23

### Modifié
- **Statistiques refaites** (retour : page illisible, textes qui se chevauchent, graphiques serrés à
  gauche) :
  - **mise en page** en cartes arrondies, sur deux colonnes (une seule si la fenêtre est étroite),
    sections *Dans le temps*, *Technique photo*, *Stockage*, *Santé de la photothèque*, séparateur
    entre les indicateurs et les graphiques ;
  - toutes les tailles viennent des polices : colonne des libellés de largeur fixe (libellé tronqué,
    texte complet dans l'infobulle), barre, valeur alignée à droite ; plus aucun chevauchement ;
  - **Photos par année sur toute la largeur**, avec la part géolocalisée en foncé ; années isolées
    (dates à vérifier, comme 1979) écartées de l'axe ;
  - **échelle logarithmique** au choix ; extensions séparées **photos / vidéos** ;
  - tranches (ISO, focales, ouvertures, vitesses, tailles) en intervalles semi-ouverts, dans l'ordre
    croissant (une focale de 20 mm tombait dans « < 20 mm ») ;
  - indicateurs précisés : *Photos* (hors vidéos), *Vidéos*, *Photos et vidéos* avec le détail,
    nombre de **fichiers sans taille connue**, taille médiane et P90, *Dates à vérifier*.
- Infobulle sur chaque barre, case et indicateur (valeur, pourcentage).

### Ajouté
- **Filtrage croisé** : un clic sur une barre, une case ou un indicateur filtre tout l'écran ; les
  filtres se cumulent (pastilles en haut, ✕ pour en retirer un) ; *Voir ces N photos dans la grille*.
- **Qualité de l'index** : part des photos analysées, avec EXIF, GPS, objectif, dimensions, empreinte ;
  date de la dernière analyse ; nombre de photos à analyser, aussi sur le bouton *Analyser*.
- **Exporter…** : instantané des statistiques en Markdown, CSV ou JSON.
- Nouveaux graphiques : photos par mois, habitudes **jour de la semaine × heure**, **périodes sans
  photos** (6 mois ou plus), lieux (noms Apple), **appareils par volume**, **appareil principal de
  chaque année**, **boîtier × objectif**, ouvertures, vitesses (flou de bougé, basse lumière),
  orientation, format (3:2, 4:3, 16:9…), **volume par année**, tailles de fichier, plus gros fichiers.
- **Santé de la photothèque** : doublons exacts (même SHA-256, place perdue), rafales (3 vues ou plus
  à 2 s d'intervalle, même appareil et mêmes dimensions), paires RAW + JPEG (place des RAW et des
  JPEG), dates à vérifier, photos sans date, sans EXIF ; chaque ligne filtre l'écran.

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application.
- Le test `test_stats` lit l'ancien format des statistiques et échoue tant qu'il n'est pas réécrit.
- Les doublons exacts ne portent que sur les photos dont l'empreinte a été calculée par la recherche
  de doublons.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.9.2] — 2026-12-23

### Modifié
- **Carte refaite** :
  - **fond OpenStreetMap** : tuiles téléchargées pour les zones affichées (2 connexions au plus,
    application identifiée), gardées 30 jours dans le cache (`~/.cache/photoexplorer_iphoto/tuiles`) :
    les zones déjà vues restent affichées hors ligne ; attribution « © les contributeurs
    d'OpenStreetMap » ; case *Fond de carte OpenStreetMap* pour s'en passer (réglage `map_tiles`) ;
  - **zoom** à la molette (autour de la souris), double-clic, touches + et −, boutons ; **déplacement**
    en faisant glisser ; *Tout voir* ;
  - **groupes recalculés selon le zoom** (cases de 60 points à l'écran) : plus d'empilement de cercles ;
    nombre de photos dans chaque cercle ;
  - **survol d'un groupe** : bulle de vignettes 40 × 40 (dix visibles, barre de défilement pour les
    autres, 300 au plus) ;
  - **clic sur un groupe** : zoom sur ce groupe (on reste dans iphotor) et vignettes 100 × 100 sous la
    carte ; **clic sur une vignette** : la photo en grand dans une visionneuse propre à la carte ;
  - les vignettes viennent du cache d'iphotor, ou du fichier si le disque est branché.
- **Visionneuse** : nouvelle ligne « Sur le disque : … · Albums : dossier › album, … » pour retrouver
  le fichier et ses albums.
- Textes de l'accueil et du README : Internet ne sert qu'au fond de carte, désactivable.
- **Ouvrir une bibliothèque** : les bibliothèques déjà ouvertes dans iphotor (indexées) et celles
  jamais ouvertes se distinguent d'un coup d'œil : coche et texte normal pour les premières, avec la
  date de leur index ; orange, gras et mention « (nouvelle) » pour les secondes ; gris pour les
  inaccessibles ; vert pour l'actuelle. Une légende est affichée sous le titre.

### Ajouté
- **Carte consultable disque débranché** : la carte et ses coordonnées (cache `metadata.sqlite3`) ne
  lisent jamais la bibliothèque ; les vignettes viennent du cache d'iphotor.

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application ni couverte par les tests.
- Le fond de carte demande une connexion Internet pour les zones jamais vues (désactivable).
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.9.1] — 2026-12-23

### Corrigé
- **Légendes des vignettes lisibles** : le titre, la date et le nom du fichier se superposaient quand le
  bureau agrandit le texte (positions fixes en pixels). La légende tient désormais sur trois lignes
  séparées (titre, date, fichier), dont les hauteurs sont mesurées sur le texte réel, et la hauteur des
  tuiles s'adapte : les rangées sont plus espacées. Même correction pour la *Chronologie* et pour les
  pastilles « VIDÉO », note, « Fichier introuvable » et « LA PLUS RICHE ».

### Ajouté
- **Bulle d'informations au survol d'une vignette** : après un court instant, une bulle près de la
  souris donne le titre, la date et l'heure, le nom du fichier, l'événement, la note, les tags et le
  début du commentaire (chemin et taille en mode dossier). Elle disparaît au clic, au défilement ou
  quand la souris quitte la vignette.

## [2.9.0] — 2026-12-23

### Ajouté
- **Aller à une page** : un clic sur « Page n / N » (ou Ctrl+G) ouvre une petite fenêtre avec le
  numéro de page, un curseur et les boutons *Première page* / *Dernière page* ; Ctrl+Début et
  Ctrl+Fin vont directement à la première et à la dernière page.
- **Nuages de mots-clés et de commentaires** (*Outils › Nuages…*, Ctrl+K, bibliothèques) :
  - onglet *Mots-clés et tags* : les mots des titres des photos (sauf quand le titre n'est que le nom
    du fichier) et des noms d'événements, les tags iphotor et les mots-clés Apple importés ; taille
    selon le nombre de photos, sans accents ni casse, mots outils et jetons à chiffres écartés ;
  - onglet *Commentaires* : chaque commentaire différent, pris comme un tout, une seule fois, avec
    son nombre de photos ; les commentaires ne servent jamais au nuage de mots ;
  - filtre, tri par fréquence ou alphabétique ; un clic affiche les photos dans la grille ;
  - commentaires et mots enregistrés dans `nuages.sqlite3`, dans le cache de la bibliothèque
    (module `iphotorlib/nuages.py`), recalculés quand l'index change.

### Corrigé
- **Mise à l'échelle HiDPI réellement appliquée** : la 2.8.0 comparait une police en points à une police
  en pixels, mais quand le bureau déclare `Xft.dpi` il agrandit les deux ; le facteur mesuré valait donc 1
  et presque rien n'était agrandi. Le facteur est désormais lu dans `Xft.dpi` (192 → 2), à défaut déduit
  de la hauteur réelle du texte, et peut être forcé par la variable d'environnement `IPHOTOR_SCALE`.
- **Fenêtres ajustées à leur contenu** : chaque fenêtre secondaire, une fois construite, s'agrandit
  jusqu'à la place que demandent ses boutons, champs et textes (sans dépasser l'écran) et se recentre.
  Plus besoin de l'étirer pour tout voir (par exemple la *Recherche avancée*).

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application ni couverte par les tests.
- Nuages : bibliothèques seulement (pas en mode dossier) ; la grille des vignettes et la barre d'outils
  ne suivent pas encore l'échelle de l'affichage.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.8.1] — 2026-12-23

### Corrigé
- **Accueil** : il occupe désormais toute la largeur de la fenêtre (marges de 48 points), au lieu
  d'une colonne centrale de largeur maximale.
- **Boîtes de message et petites fenêtres** (*À propos*, confirmations, erreurs, tags, notes, copie,
  albums, export, progression) : elles restaient étroites sur un écran HiDPI. Les dialogues standard
  de Tk suivent maintenant l'échelle (`tk scaling`, largeur des messages portée à 560 points) et les
  petites fenêtres d'iphotor s'ouvrent avec une largeur minimale (560 à 620 points).

## [2.8.0] — 2026-12-23

### Modifié
- **Plein écran et écrans HiDPI** : la fenêtre principale s'ouvre maximisée. Quand le bureau agrandit
  le texte (par exemple `Xft.dpi` à 192 sur un écran 3K), iphotor mesure ce facteur au démarrage
  (`UI_SCALE`) et agrandit en proportion ses dimensions fixes : taille des fenêtres secondaires,
  largeur des colonnes et des panneaux, hauteur des lignes des listes, largeur de retour à la ligne
  des textes. Avant, le texte occupait deux fois la place prévue et il fallait étirer les fenêtres.
- **Accueil** : il occupe toute la largeur disponible (jusqu'à 1 440 points, au lieu de 1 160 pixels)
  et toutes ses marges suivent l'échelle de l'affichage. Le titre « Iphotor » ne chevauche plus la
  ligne de version.

### Ajouté
- **Lecture des vidéos** : dans la visionneuse, un bouton ▶ au centre de l'aperçu, ou la touche
  Entrée, lance la vidéo avec VLC s'il est installé, sinon avec le lecteur vidéo par défaut du
  système. Le fichier est seulement lu. Vidéo introuvable : message avec le dernier emplacement connu.

### Problèmes connus
- Version publiée pour essai : pas encore essayée dans l'application ni couverte par les tests.
- La grille des vignettes et la barre d'outils ne suivent pas encore l'échelle de l'affichage.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

## [2.7.0] — 2026-12-23

### Ajouté
- **Vignettes conservées pour la consultation hors ligne** : quand la bibliothèque est branchée,
  iphotor prépare en arrière-plan la vignette de chaque photo qui n'en a pas encore dans son cache
  (un seul fil, qui laisse passer la grille ; arrêt si le disque est débranché, reprise au
  rebranchement). Disque débranché, toutes les vues (*Toutes les photos*, *Chronologie*, *Mes
  favoris*, *Albums*, *Événements*, *Dossiers*) montrent donc un aperçu de chaque photo. Réglage
  *Fichier › Conserver les vignettes de toute la bibliothèque (hors ligne)*, activé par défaut
  (`offline_thumbs`). Vider le cache des miniatures le désactive, pour ne pas tout refaire aussitôt.
- **Visionneuse, photo introuvable** : elle affiche la vignette conservée (agrandie) au lieu d'un
  écran vide, avec la mention « vignette conservée par iphotor », et, sous la photo, le **dernier
  emplacement connu** : nom et chemin de la bibliothèque, chemin du fichier et de l'original
  (signalé s'il est hors de la bibliothèque) ; pour un dossier, le dossier et le chemin du fichier.

### Problèmes connus
- Version publiée pour essai par l'auteur : ni essayée dans l'application ni couverte par les
  tests avant publication.
- Albums virtuels (*Collections*) et mode dossier : pas d'aperçu pour une image devenue
  introuvable.
- Pas d'archive Windows (fabrication en échec depuis la 2.5.0).

### Documentation
- **README** remis en forme : logo, badges, sommaire, icônes, encadrés (note, avertissement,
  important), tableaux du panneau gauche, des fichiers de données et des tests, sections *Tutoriel
  vidéo* et *État du projet*. La capture de la page d'accueil pointait vers un fichier inexistant
  (`docs/captures/v2/14_accueil.png`) : elle utilise désormais `iphotorlib/assets/accueil-clair.png`.
  La mention de l'option des sous-dossiers parmi les préférences enregistrées est retirée.
- **CONTEXT** : historique complet des versions et des commits, détail du travail des 21 et
  22 décembre, méthode de travail convenue (tests à la fin, sur demande), identifiants et règles du
  panneau en accordéon, liste détaillée et priorisée de ce qu'il reste à faire (§ 8 : essai de la
  2.6.0, tests à relancer et à écrire, échecs connus, version Windows, captures et vidéo,
  documentation, points à surveiller).
- **CHANGELOG** : titres des versions 2.0.0 et 1.5.0 réparés ; tutoriel vidéo ajouté à la 2.6.0.

## [2.6.0] — 2026-12-21

### Modifié
- **Panneau gauche en accordéon** : un clic sur une ligne la déplie ou la replie, et referme les autres
  branches du même niveau. *Toutes les photos* se déplie par année puis par mois ; *Albums* suit la
  hiérarchie des dossiers d'albums (au lieu d'une liste à plat) ; *Dossiers* montre désormais les dossiers
  du disque contenant les originaux, avec leurs sous-dossiers (les dossiers d'albums d'iPhoto et de Photos
  sont sous *Albums*). Chaque branche peut être copiée par un clic droit.
- **Mode « Explorer un dossier »** : ouvrir un dossier affiche toujours ses images et celles de tous ses
  sous-dossiers. La case *Inclure les sous-dossiers* est cochée à chaque ouverture ; la décocher limite
  l'affichage au dossier en cours (choix conservé par F5, mais plus mémorisé d'un dossier ou d'une session
  à l'autre : le réglage `folder_recursive` disparaît).

### Ajouté
- **Tutoriel vidéo** (dossier `video/`, 15/12/2026) : scénario complet en français (environ 8 min 30,
  `video/scenarios/tutoriel-fr.ts`), capture des écrans réels de l'application sur la photothèque de
  démonstration (`video/capture/parcours.py`, `capturer.py`, `modele.html`), configuration video-studio
  et description YouTube.

### Corrigé
- Panneau gauche : les nombres à partir de 1 000 ne sont plus coupés.

### Problèmes connus
- Le panneau en accordéon n'a pas encore été essayé dans l'application ni couvert par les tests.
- Pas d'archive Windows : la fabrication de l'exécutable échoue depuis la 2.5.0 (le README le signale).
- Tests d'interface en échec : débordement de la page d'accueil en 900x560 (déjà présent en 2.5.0) et
  barre d'outils étroite (« icônes seules », origine non établie). Le test « Photos 5+ : albums et
  favoris » (`test_gui_21.py`) échouera probablement : il cherche un album au premier niveau de
  *Albums*, or cet album est désormais rangé dans son dossier.
- Les captures d'écran et le tutoriel vidéo montrent encore l'ancien panneau gauche.

## [2.5.0] — 2026-12-05

### Ajouté
- **Page d'accueil intégrée** : bouton *Accueil* de la barre supérieure, *Affichage › Accueil* ou
  *Aide › Accueil d'iphotor*. Elle s'affiche dans la fenêtre principale, à la place de l'explorateur, qui
  garde son état. Sections : présentation (avec une vraie capture de l'interface sur la bibliothèque de
  démonstration, claire ou sombre selon le thème), avantages, fonctionnalités en quatre familles,
  compatibilité des bibliothèques et des formats (dépendances facultatives précisées), confidentialité,
  plateformes (version tirée de `APP_VERSION`), appel à l'action. Les boutons et liens déclenchent les
  actions existantes : ouvrir une bibliothèque ou un dossier, recherche avancée, chronologie, doublons,
  analyse des métadonnées, statistiques, carte, album virtuel, panier, export, diaporama, diagnostic,
  emplacement des données. Mise en page adaptée à la largeur (3, 2 ou 1 colonne), thèmes clair et sombre.
- L'accueil s'affiche au premier lancement (aucune bibliothèque ni aucun dossier ouvert auparavant), ou à
  chaque démarrage si la case *Afficher cet accueil au démarrage* est cochée (réglage `home_startup`).
  La dernière bibliothèque est chargée en arrière-plan comme avant. Au premier lancement, la fenêtre
  « Ouvrir une bibliothèque » n'est plus ouverte d'office : l'accueil propose ses boutons.
- Contenu de la page dans `iphotorlib/accueil.py` (sans Tkinter) ; captures dans `iphotorlib/assets/`,
  installées par le paquet Debian et embarquées dans l'exécutable Windows. Nouvelles icônes : accueil,
  bouclier, écran, hors ligne. Tests : `tests/test_accueil.py`.
- **Version Windows** : exécutable autonome `iphotor-<version>-windows-x64.zip` (PyInstaller, Python
  non requis), fabriqué et testé par GitHub Actions sur Windows (tests unitaires, tests de l'interface,
  essai de l'exécutable : diagnostic et indexation d'une bibliothèque de démonstration), joint
  automatiquement aux releases. Script `packaging/build_windows.py` ; icône générée depuis le logo.
- Module `iphotorlib/osutil` : différences entre systèmes en un seul endroit — dossiers de l'application
  (`%LOCALAPPDATA%` / `%APPDATA%` sous Windows, XDG ailleurs), ouverture avec l'application par défaut
  (`os.startfile` / `xdg-open`), lecteurs à explorer (`C:\`, `E:\`…), copie d'image dans le
  presse-papiers de Windows, URI SQLite.
- `tests/test_osutil.py` : garde-fou de lecture seule avec des chemins Windows (casse, lecteurs,
  séparateurs mêlés), URI SQLite avec espaces, `#`, `%`, `?` et accents.

### Modifié
- Barre supérieure étroite (moins de 1180 px) : champ de recherche un peu plus court, pour laisser la
  place au bouton *Accueil* (réduit à son icône).
- **Garde-fou de lecture seule** : une seule implémentation, qui compare les chemins sans tenir compte
  de la casse sous Windows (`D:\Photos\Lib` et `d:\photos\lib` désignent le même dossier).
- Noms réservés de Windows (`CON`, `NUL`, `COM1`…) évités lors des copies.
- Molette de la souris dans la fenêtre des statistiques sous Windows.
- Exécutable sans console : `--diagnostic` et `--verifier` s'affichent dans la console qui l'a lancé.

### Corrigé
- Ouverture en lecture seule d'une base SQLite dont le chemin contient `#` ou `?` (URI mal formée).

## [2.4.0] — 2026-11-28

### Ajouté
- **Barre d'outils** sous la barre supérieure : les fonctions principales en un clic, en quatre groupes —
  *Explorer* (recherche avancée, chronologie, carte, statistiques), *Analyser* (doublons, comparer,
  analyser les métadonnées), *Partager* (diaporama, exporter, panier), *Organiser* (album virtuel,
  informations Apple) — et *À propos de la photothèque* à droite. Icône au-dessus du libellé ; la barre
  prend la forme la plus complète qui tient dans la fenêtre (libellés complets, courts, puis icônes
  seules), avec une info-bulle sur chaque bouton. Les boutons sans objet dans le mode courant sont grisés.
- *Affichage › Barre d'outils* pour la masquer ou l'afficher (mémorisé).
- Nouvelles icônes : carte, statistiques, doublons, comparaison, export, analyse, panier, personnes,
  album virtuel.
- Bouton *Panier* : ajoute la sélection au panier, ou ouvre le panier s'il n'y a pas de sélection.

### Corrigé
- Barre supérieure : le bouton « Ouvrir un dossier… » était tronqué entre 1480 et 1660 px de large.

## [2.3.0] — 2026-11-28

### Ajouté
- **Lieux des bibliothèques Photos 5 à 10** (*Outils › Importer mots-clés, personnes et lieux Apple…*) :
  le géocodage inverse calculé par Photos (`ZREVERSELOCATIONDATA`, archive NSKeyedArchiver) est
  décodé sans instancier aucune classe ; libellé « ville, région, pays » tiré de l'adresse postale,
  à défaut des lieux de la fiche. Affiché sous la photo, critère « Lieu (Apple) » de la recherche
  avancée, nom des points de la carte. Fiches invalides ou illisibles ignorées (signalées).
- **Coordonnées GPS de la base Photos** (Photos 5 à 10, `ZLATITUDE` / `ZLONGITUDE`) : enregistrées dans
  l'index, elles complètent celles des EXIF sur la carte — photos dont l'original est resté dans
  iCloud, fichiers sans GPS — et la carte s'ouvre même avant l'analyse des métadonnées. La fenêtre
  d'informations d'une photo sans GPS dans son fichier affiche la position tenue par Photos.
- Index des bibliothèques : schéma 6 (reconstruction automatique).

## [2.2.0] — 2026-11-28

### Ajouté
- **Photos 5 à 10** (macOS 10.15 Catalina → macOS 15 Sequoia) : la version exacte de Photos est lue
  dans la base (`Z_METADATA`, `PLModelVersion`) et affichée dans la liste des bibliothèques et dans
  *À propos de la photothèque*. Une version plus récente est ouverte avec un avertissement.
- **Originaux restés dans iCloud** (« Optimiser le stockage ») : l'aperçu local de Photos est affiché
  au lieu d'une vignette « introuvable » ; album spécial « Originaux dans iCloud ».
- **Photothèque partagée iCloud** (Photos 8 et plus) : album spécial « Photothèque partagée ».
- **Description** des photos (Photos 5+) reprise comme commentaire.
- **Mots-clés et personnes** des bibliothèques Photos 5+ (*Outils › Importer mots-clés, personnes et lieux Apple*) :
  `ZKEYWORD` et `ZPERSON`/`ZDETECTEDFACE`, colonnes détectées selon la version.
- Tests : une bibliothèque synthétique par version (5 à 10) avec photos masquées, corbeille,
  originaux iCloud, retouches, vidéo, photothèque partagée, mots-clés et personnes.

### Modifié
- Les photos **masquées** dans Photos ne sont plus affichées (comme dans Photos) ; leur nombre est
  indiqué dans *À propos de la photothèque*, avec les autres remarques de lecture.
- Index des bibliothèques : schéma 5 (reconstruction automatique à la première ouverture).

## [2.1.0] — 2026-11-28

### Ajouté
- **Photos 5 et suivantes** (`Photos.sqlite`, macOS 10.15+) : lecture partielle **expérimentale** — photos,
  vidéos, albums, dossiers, favoris, moments (événements). Schéma détecté, base copiée dans le cache.
- **Visionneuse** : zoom à la molette ou avec + / −, 0 pour ajuster, 1 ou double-clic pour 100 %,
  panoramique à la souris ; rechargement en pleine résolution pour vérifier la netteté.
- **Taille des vignettes réglable** (100 à 400 px), curseur dans la barre d'état.
- **Tri** de la grille en mode bibliothèque : date, note, nom.
- **Défilement continu** en option (Affichage), avec chargement progressif et vignettes limitées
  à la zone visible.
- **Fichiers introuvables** : entrée du panneau gauche (bibliothèque) listant les photos dont aucun
  fichier n'est accessible ; copie de la liste.
- **Recherche par tag** dans la barre de recherche (`#tag`) avec autocomplétion.
- **Notes personnelles** (touche N), stockées dans `annotations.sqlite3`, affichées dans la
  visionneuse, cherchables et exportées.
- **Renommer / fusionner un tag** sur toutes les photos (clic droit sur le tag).
- **Panier d'export** (touche B) : photos de plusieurs albums et sources, copiées en une fois.
- **Copie renommée** selon un motif (`{date}`, `{legende}`, `{compteur:3}`…), conversion en JPEG
  et réduction facultatives (EXIF conservé).
- **Galerie HTML statique** (Exporter les métadonnées › Galerie HTML).
- **Doublons entre bibliothèques** : comparaison avec les empreintes déjà calculées des autres
  bibliothèques récentes.
- **Aide › À propos de la photothèque** : période couverte, appareils, plus grandes photos.

### Corrigé
- `iphotorlib` installé ne masque plus la copie située à côté du script.

## [2.0.0] — 2026-11-27

Évolution fonctionnelle majeure. Détails : [docs/guide-fonctionnalites.md](docs/guide-fonctionnalites.md),
[docs/rapport-final-v2.md](docs/rapport-final-v2.md).

### Ajouté
- Sélection multiple (Ctrl+clic, Maj+clic, Ctrl+A, Échap) et barre d'actions groupées.
- Recherche avancée multicritère (ET/OU), recherches enregistrées, albums intelligents.
- Chronologie (années, mois, jours).
- Albums virtuels multi-sources (source « Collections »).
- Index des métadonnées incrémental (EXIF, GPS), statistiques, carte hors ligne.
- Détection des doublons et quasi-doublons (sans suppression), comparaison de photos.
- Diaporama, export CSV / JSON, dossiers récents et favoris, surveillance passive.
- Import expérimental des mots-clés, personnes et lieux Apple.
- Surveillance des disques externes, diagnostic (`--diagnostic`), nettoyage des caches.
- RAW et HEIC en mode dossier ; rawpy et pillow-heif facultatifs.
- Paquet `iphotorlib` et suite de tests (`tests/`).

## [1.5.0] — 2026-11-27

Modernisation complète de l'interface. Aucune fonctionnalité, aucun raccourci et aucune règle
de lecture seule ne change. Détails et captures avant/après :
[docs/rapport-modernisation-design.md](docs/rapport-modernisation-design.md).

### Modifié

- **Nouvelle identité visuelle** : thème clair par défaut (fond #F5F6F8, panneaux blancs, bleu
  #3978D5), police système unique (Cantarell, Noto Sans ou DejaVu Sans selon le système),
  hiérarchie typographique et espacements cohérents.
- **Icônes** : un seul jeu d'icônes au trait, dessinées par iphotor (aucun fichier ni accès
  réseau), à la place des emojis et symboles Unicode disparates.
- **Boutons, champs et cases à cocher arrondis**, avec états survol, pressé, désactivé et focus
  clavier ; bouton principal en bleu dans chaque fenêtre.
- **Barre supérieure** : logo, sélecteur de mode segmenté, boutons « Ouvrir une
  bibliothèque » et « Ouvrir un dossier », champ de recherche arrondi. Elle s'adapte à la
  largeur de la fenêtre (libellés réduits puis icônes seules, avec info-bulles).
- **Panneau latéral** : icônes par rubrique, flèches de dépliage fines, sélection bleu doux,
  survol des lignes, nom de la source en tête.
- **Galerie** : vignettes en cartes arrondies avec ombre douce, miniatures à coins arrondis,
  badges lisibles (vidéo, note, favori, fichier introuvable) ; la photo affichée dans la
  visionneuse est encadrée dans la grille. Titre de la vue et pagination au-dessus de la grille ;
  options du mode dossier dans une barre dédiée.
- **Visionneuse** : fond neutre sombre, photo centrée avec marge, flèches précédente/suivante en
  surimpression, barre d'actions à icônes (Favori, Tags, Infos, Copier, Chemin, Copier vers…,
  Ouvrir) et informations sous la photo.
- **Fenêtres secondaires** harmonisées (en-tête avec icône, pied de fenêtre avec bouton
  principal) : bibliothèques, tags, EXIF, copie, progression.
- **Barre d'état** discrète, avec l'indicateur « Lecture seule ».
- Contraste du texte secondaire relevé (WCAG AA, 4,5:1).

### Ajouté

- **Thème sombre** facultatif : menu *Affichage › Thème sombre* ou bouton lune/soleil de la barre
  supérieure ; le choix est mémorisé.

## [1.4.0] — 2026-11-23

### Ajouté

- **Copier une photo dans le presse-papiers** (Ctrl+C) : l'image se colle dans une autre
  application. Utilise `wl-copy` ou `xclip` s'ils sont installés, sinon GTK.
  *Copier le chemin du fichier* (Ctrl+Maj+C) copie le chemin sous forme de texte.
- **Copier vers un dossier** : une photo (Ctrl+S), un album, un événement, une année
  d'événements, un dossier iPhoto (avec sa structure d'albums), un dossier exploré (avec ses
  sous-dossiers), les favoris, un tag ou les résultats d'une recherche. Clic droit dans le
  panneau gauche, ou *Fichier › Copier l'élément sélectionné vers un dossier…* (Ctrl+Maj+S).
  - Choix de la version affichée (retouchée) ou du fichier original.
  - Aucun fichier existant n'est remplacé ; la date de modification est conservée ; noms
    compatibles avec les clés USB.
  - Destination refusée si elle se trouve dans une bibliothèque ou dans le dossier consulté.
  - Copie en arrière-plan avec progression, annulation et bilan (fichiers introuvables).
- **Favoris** (touche F) : entrée « ♥ Mes favoris » dans le panneau gauche, cœur sur les
  vignettes.
- **Tags** (touche T) : tags libres sur chaque photo, entrée « 🏷 Tags » dans le panneau
  gauche, retrait d'un tag de toutes les photos.
- Favoris et tags enregistrés dans `~/.local/share/iphotor/annotations.sqlite3`, jamais dans
  la bibliothèque ni dans les fichiers.
- **Informations EXIF** (touche I) : résumé en français (appareil, objectif, date, exposition,
  ouverture, ISO, focale, flash, GPS…) et toutes les balises par groupe, copie du texte,
  position GPS sur OpenStreetMap. Fichiers HEIC lus avec `exiftool` s'il est installé.
- Menu contextuel (clic droit) sur les vignettes et dans la visionneuse ; nouveaux boutons dans
  la visionneuse (Favori, Tags, EXIF, Copier, Copier vers…).

### Modifié

- Le bouton « Ouvrir avec l'application par défaut » de la visionneuse devient « Ouvrir ↗ ».
- La fenêtre des raccourcis clavier liste les nouvelles actions.
- Paquet .deb : recommande `gir1.2-gtk-3.0` et suggère `wl-clipboard`, `xclip` et
  `libimage-exiftool-perl`.

## [1.3.0] — 2026-11-23

### Ajouté

- **Mode « Explorer un dossier »** : ouverture de n'importe quel dossier de l'ordinateur ou
  d'un disque externe (bouton *Ouvrir un dossier…*, *Fichier › Ouvrir un dossier…*,
  Ctrl+Maj+O), avec le sélecteur de dossiers de Tk.
  - Images JPG, JPEG, PNG, GIF, BMP et TIFF, en grille paginée (100 par page), avec le nom
    du fichier, la date de modification et la taille sous chaque miniature.
  - Option *Inclure les sous-dossiers*, avec l'arborescence des sous-dossiers dans le panneau
    gauche.
  - Tri par nom (ordre naturel), date de modification ou taille, dans les deux sens.
  - Recherche par nom de fichier, insensible à la casse et aux accents.
  - Visionneuse partagée avec les bibliothèques : navigation précédente / suivante,
    dimensions et chemin d'accès de l'image.
  - Analyse en arrière-plan, annulée si un autre dossier est choisi. Les dossiers
    inaccessibles et les fichiers illisibles sont signalés sans interrompre l'application.
  - Miniatures en cache dans `~/.cache/photoexplorer_iphoto/dossiers/`, jamais dans le
    dossier consulté.
- Barre des modes **Bibliothèque iPhoto** / **Explorer un dossier** : chaque mode conserve son
  état de navigation (sélection, page, recherche, position dans la grille).
- La visionneuse affiche aussi les dimensions des photos des bibliothèques.
- Raccourci F5 : recharger la bibliothèque ou le dossier.

### Modifié

- *Fichier › Recharger la bibliothèque* devient *Fichier › Recharger* (selon le mode).
- Un long chemin dans le sous-titre ne réduit plus le champ de recherche.
- Message plus clair pour une image dont le format n'est pas reconnu.

## [1.2.0] — 2026-11-23

### Ajouté

- **Bibliothèques Photos 1 à 4** (macOS 10.10 à 10.14, `.photoslibrary` avec `database/photos.db`
  ou `Library.apdb`) :
  - photos, titres, descriptions, notes ;
  - albums et dossiers de l'utilisateur, avec l'ordre personnalisé quand il existe ;
  - « moments » regroupés par jour et par lieu, utilisés comme événements ;
  - album « Favoris ».

  La base est copiée avec son journal WAL dans le cache, puis lue depuis cette copie.
- **HEIC** : affichage des photos d'iPhone via GdkPixbuf (`heif-gdk-pixbuf`).
- **RAW** : affichage de l'aperçu JPEG intégré aux fichiers RAW au format TIFF (CR2, NEF, ARW,
  DNG, PEF, SRW) quand aucune version JPEG n'existe, avec l'orientation de l'appareil.
- Visionneuse : l'origine de l'image affichée est indiquée (version retouchée, rendu du RAW,
  aperçu intégré, miniature).

### Modifié

- La fenêtre « Ouvrir une bibliothèque » accepte les bibliothèques Photos 1 à 4. Seules les
  bibliothèques Photos 5 et suivantes (`Photos.sqlite`) restent signalées comme non prises en charge.
- La validité de l'index dépend désormais de la base Photos et de son journal WAL pour ces
  bibliothèques.
- Paquet .deb : recommande `python3-gi`, `gir1.2-gdkpixbuf-2.0` et `heif-gdk-pixbuf`.

## [1.1.0] — 2026-11-23

### Ajouté

- **Plusieurs bibliothèques** : *Fichier › Ouvrir une bibliothèque…* (Ctrl+O). La fenêtre
  liste les bibliothèques récentes et celles détectées sur les disques montés, avec leur état,
  et propose un bouton *Parcourir…*. Les bibliothèques Photos (`.photoslibrary`) sont
  signalées comme non prises en charge.
- Sous-menu *Fichier › Bibliothèques récentes*. Au démarrage, la dernière bibliothèque
  utilisée est rouverte. Préférences dans `~/.config/iphotor/config.json`.
- **Cache séparé par bibliothèque** : `~/.cache/photoexplorer_iphoto/bibliotheques/<nom>-<empreinte>/`.
  L'ancien cache unique est migré automatiquement.
- Un clic sur le libellé d'une rubrique (Albums, Événements, Dossiers) la déplie ou la replie.
- Paquet Debian `iphotor_<version>_all.deb`, construit avec `packaging/build-deb.sh`.
  Il installe la commande `iphotor`, une entrée de menu et une icône.

### Corrigé

- La rubrique « Albums » (et les autres rubriques) ne pouvait plus être repliée une fois
  sélectionnée : elle était rouverte à chaque clic, et masquait les rubriques suivantes.

### Modifié

- `--bibliotheque` vaut par défaut la dernière bibliothèque ouverte.
- Le message « Bibliothèque inaccessible » ne cite plus un disque en particulier.

## [1.0.0] — 2026-11-23

Première version fonctionnelle.

### Ajouté

- **Lecture d'AlbumData.xml** avec `plistlib` : photos, albums, dossiers, événements (Rolls).
  Prise en charge de `KeyList` et de `KeyListString`, tolérance aux champs absents ou invalides.
- **Index local SQLite** dans `~/.cache/photoexplorer_iphoto/index.sqlite3`. Il est
  reconstruit uniquement si la taille ou la date de modification du XML change. L'écriture
  passe par un fichier temporaire renommé à la fin.
- **Arborescence** avec les rubriques Toutes les photos, Albums (liste à plat avec le chemin
  du dossier), Événements (regroupés par année) et Dossiers (hiérarchie dépliable).
  Le nombre de photos est affiché pour chaque entrée.
- **Grille de vignettes** paginée par 100. Chaque vignette indique la légende ou le nom de
  fichier, la date et la note. Des badges signalent les vidéos et les fichiers introuvables.
- **Cache de vignettes** (200 px) alimenté à la demande, chargé par 4 threads. Les vignettes
  en cache restent visibles quand le disque est débranché.
- **Visionneuse** : image ajustée à la fenêtre sans déformation, légende, commentaire, date,
  note, fichier et événement. Navigation au clavier (←/→, Début/Fin, Échap). Bouton
  d'ouverture avec l'application par défaut.
- **Affichage des RAW CR2** à partir de leur JPEG dans `Previews` (`ImagePath`), avec repli
  sur `OriginalPath` puis `ThumbPath`.
- **Recherche** insensible à la casse et aux accents. Elle porte sur la légende, le
  commentaire, le nom de fichier et l'événement des photos, ainsi que sur les noms d'albums,
  de dossiers et d'événements. Portée : toute la photothèque ou l'album sélectionné.
- **Conversion des chemins** macOS (`/Volumes/…`) vers l'emplacement Linux de la bibliothèque, avec tolérance NFC/NFD (HFS+).
- **Option `--verifier`** : contrôle de cohérence des relations entre albums, dossiers,
  événements et photos, et présence des fichiers sur un échantillon.
- **Options** `--reindexer` et `--bibliotheque` (variable `IPHOTOR_LIBRARY`).
- **Menu Fichier** : recharger, reconstruire l'index, vider le cache des miniatures,
  informations sur le cache.
- **Messages d'erreur en français** : bibliothèque inaccessible, fichier introuvable, image
  illisible, album vide, XML endommagé.
- **Garde-fou de lecture seule** (`LibraryManager.assert_outside`) : toute écriture dans la
  bibliothèque est refusée.

### Notes techniques

- Les événements sont reliés aux Rolls par `GUID` = `ProjectUuid`, car `AlbumId` ≠ `RollID`.
- Les clés obsolètes présentes dans les `KeyList` de dossiers sont ignorées.
- Le nom d'événement est stocké dans la table `photos`, pour garder des requêtes paginées
  sous 0,1 s.

[2.1.0]: ../../releases/tag/v2.1.0
[2.0.0]: ../../releases/tag/v2.0.0
[1.5.0]: ../../releases/tag/v1.5.0
[1.4.0]: ../../releases/tag/v1.4.0
[1.3.0]: ../../releases/tag/v1.3.0
[1.2.0]: ../../releases/tag/v1.2.0
[1.1.0]: ../../releases/tag/v1.1.0
[1.0.0]: ../../releases/tag/v1.0.0
