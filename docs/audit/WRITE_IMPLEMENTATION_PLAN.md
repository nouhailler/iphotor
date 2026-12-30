# Plan d'implémentation V5 — mode WRITE et GPS Geotagging

> [!IMPORTANT]
> Phase 0, **29/12/2026**. **Proposition à valider par l'auteur avant toute implémentation.**
> Fondée sur le code réel ([`EXISTING_READ_ONLY_ARCHITECTURE.md`](EXISTING_READ_ONLY_ARCHITECTURE.md))
> et sur ses constats et risques ([`WRITE_ARCHITECTURE_AUDIT.md`](WRITE_ARCHITECTURE_AUDIT.md)).
> Les questions encore ouvertes sont au § 9.

## 1. Périmètre de la V5 (décisions de l'auteur du 29/12)

| Inclus | Exclu |
|---|---|
| **JPEG** (`image/jpeg` reconnu par son contenu, pas par l'extension) | TIFF, HEIC, DNG, RAW, vidéos : lecture seule, écriture refusée |
| Photos du **mode dossier** (`MODE_FOLDER`), sous la racine ouverte | bibliothèques iPhoto / Photos, **même ouvertes comme dossier** ; albums virtuels ; historiques |
| **Une photo à la fois**, choisie par l'utilisateur | toute modification groupée ou récursive |
| `GPSLatitude`, `GPSLatitudeRef`, `GPSLongitude`, `GPSLongitudeRef` ; `GPSAltitude`, `GPSAltitudeRef` sur demande | tout autre champ (sauf `GPSVersionID`, voir § 9) |
| Recherche d'adresse **en ligne**, sur demande | — |
| Debian 13 | Windows, macOS (à voir tout à la fin) |

Le mode lecture seule reste le mode normal. Rien n'écrit dans une photo sans l'ouverture du dialogue
« Localisation GPS », la prévisualisation et une confirmation explicite.

## 2. Architecture proposée

```
iphotor.py (interface)                  iphotorlib/ecriture/ (Write Service, sans Tk)
──────────────────────                  ─────────────────────────────────────────────
ExifDialog ─ « Localisation GPS… »      service.py     contrat public, seul point d'entrée
GpsLocationDialog  ── demande ──►       autorisation.py racine, parents, liens, propriétaire,
  (carte, marqueur, adresse,                            liens physiques, empreinte du fichier
   saisie, prévisualisation,            exiftool.py    appel sans shell, délai, version, -o
   historique, restauration)            sauvegarde.py  copie, SHA-256, manifeste, restauration
        ▲                               gps.py         décimal ⇄ DMS, références, validation
        └── résultat structuré ──────   geocodage.py   adresse → coordonnées (en ligne)
                                        journal.py     statuts, historique, reprise
```

Règles :
- **Seul `iphotorlib/ecriture/` peut écrire dans un original.** L'interface ne reçoit jamais de
  méthode d'écriture : elle transmet une demande, et le service refait tous ses contrôles.
- Le moteur de lecture et ses garde-fous (`assert_outside`, `check_destination`,
  `_protected_roots`) **restent inchangés**. Le service ne les contourne pas : il a son propre
  contrôle, plus strict.
- Un test final vérifiera qu'aucun autre module n'importe `iphotorlib.ecriture` ni n'appelle
  ExifTool en écriture.
- **Pas d'ExifTool → pas de WRITE** : le bouton est inactif et le diagnostic en explique la raison.

### 2.1 Contrat du service

Correspondance avec les noms du cahier (§ 3.4).

| Cahier | Python | Rôle |
|---|---|---|
| `inspectWritableFile` | `inspect_writable_file(path, folder_root)` | contrôles d'autorisation (§ 3) ; renvoie un **jeton** gardé par le service, avec l'empreinte du fichier et ses coordonnées actuelles, ou un refus motivé |
| `previewGpsChange` | `preview_gps_change(ticket, lat, lon, alt=None)` | valide les coordonnées, liste les champs qui changent (avant / après) |
| `createBackup` | `create_backup(ticket)` | copie vérifiée et manifeste (§ 4) |
| `writeGpsMetadata` | `write_gps_metadata(ticket, change, confirmed)` | les 13 étapes du § 5.5 du cahier ; refus si `confirmed` est faux |
| `verifyGpsMetadata` | `verify_gps_metadata(operation_id)` | relecture ExifTool et Pillow, comparaison des autres champs et des pixels |
| `restoreOriginal` | `restore_original(operation_id, confirmed)` | restauration octet pour octet, vérifiée |
| `getWriteHistory` | `get_write_history(path=None)` | opérations d'une photo ou de toutes |

Les erreurs sont structurées : `WriteRefused(code, message)`, avec des codes stables
(`HORS_RACINE`, `BIBLIOTHEQUE_APPLE`, `LIEN_SYMBOLIQUE`, `LIEN_PHYSIQUE`, `FORMAT_NON_VALIDE`,
`FICHIER_MODIFIE`, `SAUVEGARDE_IMPOSSIBLE`, `EXIFTOOL_ABSENT`…).

Le jeton est un identifiant tiré au hasard, connu du seul service, valable pour un fichier, un
appel d'inspection et une durée limitée. **Un chemin seul ne vaut jamais autorisation.**

## 3. Contrôle d'autorisation (phase 1)

Pour `inspect_writable_file`, dans l'ordre, chaque échec étant un refus :

1. ExifTool présent, version lue (`exiftool -ver`) et au moins égale à la version testée.
2. `folder_root` est la racine du mode dossier ouvert (fournie par `MainWindow`, jamais par la photo).
3. Aucun composant du chemin n'est un lien symbolique ; `realpath(path)` est sous
   `realpath(folder_root)` (`osutil.is_inside`) ; pas de `..` résiduel.
4. **Aucun parent jusqu'à la racine du disque n'est une bibliothèque Apple** : `library_kind()`,
   `AlbumData.xml`, `database/`, suffixe `.photoslibrary`, nom `iPhoto Library` (constat C1).
5. Fichier ordinaire, `st_nlink == 1`, appartenant à l'utilisateur, lisible et inscriptible, sur
   un système de fichiers monté en écriture.
6. **Contenu JPEG** : signature `FF D8 FF`, ouverture Pillow `format == "JPEG"` et type de fichier
   ExifTool `JPEG`.
7. Empreinte : périphérique, inode, taille, `mtime_ns`, SHA-256.

## 4. Sauvegardes et restauration (phase 2)

**Emplacement** (décisions de l'auteur des 29/12 : « sur le disque du dossier, dans un espace dédié
aux JPEG », puis « dossier choisi une fois ») :

```
<dossier de sauvegarde choisi pour ce disque>/AAAA/MM/<identifiant d'opération>/
    original.jpg          copie complète de l'original
    manifeste.json        photo, chemin, SHA-256, taille, dates, droits, métadonnées avant / après,
                          champs modifiés, vérification, statut, horodatages
```

- La **première fois** qu'une photo d'un disque est modifiée, iphotor demande de **choisir un dossier
  de sauvegarde sur ce disque**, puis le retient. Il y a un dossier par disque, repéré par son point
  de montage et son identifiant de système de fichiers, dans `Settings`.
- Le service vérifie que ce dossier :
  - est sur le **même système de fichiers** que la photo (même `st_dev`) ;
  - est inscriptible ;
  - n'est **ni dans le dossier ouvert**, ni dans une bibliothèque Apple, ni dans une autre source
    protégée.
  Sinon, il refuse et redemande un dossier.
- Une photo située **dans un dossier de sauvegarde** n'est jamais modifiable, même si ce dossier est
  ouvert en mode dossier.
- *Précision de l'étape 2* : le dossier doit être un **espace dédié**. Il est vide, ou c'est déjà
  un dossier de sauvegarde d'iphotor ; sinon, iphotor propose d'y créer « Sauvegardes iphotor ». Un
  marqueur `.iphotor-sauvegardes` est posé à sa racine, et tout fichier situé sous ce marqueur est
  refusé, même si les réglages sont perdus. Sans espace dédié, choisir par exemple le dossier
  personnel aurait rendu toutes ses photos non modifiables.
- Un **disque débranché** rend ses sauvegardes indisponibles : l'historique le montre, et aucune
  écriture ni restauration n'est possible sur ce disque tant qu'il manque.

Ordre, avant toute écriture :
1. lire l'original ;
2. calculer son SHA-256 ;
3. capturer ses métadonnées (`exiftool -j -G1 -a -n`) ;
4. le copier dans un fichier temporaire du dossier de sauvegarde, puis `fsync` et renommage ;
5. vérifier la taille et le SHA-256 de la copie ;
6. écrire le manifeste (temporaire, `fsync`, `os.replace`) ;
7. alors seulement, autoriser l'écriture.

**Restauration** :
1. vérifier la présence et le SHA-256 de la sauvegarde ;
2. demander une confirmation ;
3. comparer l'état actuel du fichier à celui qui a été écrit, et avertir s'il a changé depuis ;
4. copier dans un temporaire du même dossier, puis `os.replace` ;
5. vérifier que le SHA-256 final est égal à celui de l'original ;
6. inscrire l'opération au journal.

**Journal** : chaque manifeste est la référence. Un index central
`~/.local/share/iphotor/ecriture/journal.sqlite3` sert à l'historique global et repère les
opérations dont le disque est débranché. Au démarrage, une opération restée `BACKUP_CREATED` ou
`WRITING` passe en **`RECOVERY_REQUIRED`** et est signalée. Rien n'est supposé intact.

## 5. Écriture GPS (phase 3)

1. Contrôles du § 3, recontrôle de l'empreinte du jeton.
2. Validation des coordonnées : finies, latitude dans [-90, 90], longitude dans [-180, 180],
   altitude finie si elle est demandée ; référence N/S/E/O déduite du signe ; précision DMS au
   centième de seconde.
3. Sauvegarde vérifiée (§ 4).
4. `exiftool -n -o <dossier de la photo>/.iphotor-ecriture-<id>.jpg -GPSLatitude=… -GPSLatitudeRef=…
   -GPSLongitude=… -GPSLongitudeRef=… [-GPSAltitude=… -GPSAltitudeRef=…] -- <original>`.
   L'original n'est jamais ouvert en écriture. Il n'y a ni shell, ni argument libre, et un délai
   s'applique.
5. Vérification **du temporaire**, avant de toucher à l'original :
   - coordonnées relues par ExifTool **et** par Pillow ;
   - tous les autres champs EXIF / XMP / IPTC / MakerNotes identiques (`-j -G1 -a`, liste blanche
     des différences admises) ;
   - dimensions, orientation et profil ICC identiques ;
   - **pixels décodés et flux compressé identiques** ;
   - fichier lisible.
6. Recontrôle de l'empreinte de l'original. Si quelque chose a changé, on abandonne : le temporaire
   est supprimé et l'original reste intact.
7. Copie des droits (`shutil.copymode`). **Remise de la date de modification d'origine** sur le
   temporaire (`os.utime(..., ns=(atime_ns, mtime_ns))` : décision de l'auteur, conserver la date).
   Puis `fsync`, `os.replace(temporaire, original)` et `fsync` du dossier.
8. Relecture finale de l'original (même vérification), puis statut **`VERIFIED`**. Sinon, statut
   `FAILED` ou `RECOVERY_REQUIRED`, avec la proposition de restaurer.
9. Mise à jour **explicite et obligatoire** de `photo_meta` et `photo_place` pour cette photo, puis
   rafraîchissement de la fiche, de la grille et de la carte. Comme la date est conservée, et que la
   taille peut l'être aussi, la signature `taille:mtime` des caches ne suffit plus à repérer le
   changement (constat C5). L'historique des dossiers ne signalera pas le fichier comme modifié :
   c'est l'historique des modifications qui en garde la trace.

## 6. Interface (phases 3 et 5)

Dans la fenêtre EXIF d'une photo de dossier, un bouton **« Localisation GPS… »**. S'il est
inactif, une bulle en donne la raison (format, bibliothèque, ExifTool…). Il ouvre
`GpsLocationDialog` (`_Dialog`, thème actuel), avec :
- **carte** : tuiles OSM en cache, marqueur déplaçable à la souris, zoom (à partir de
  `cartefixe` / `tiles`) ;
- **recherche d'adresse** : champ et bouton « Rechercher » ; seule l'adresse saisie est envoyée,
  sur confirmation la première fois ; liste des résultats ; cache local ;
- latitude et longitude (décimal ou DMS), case « Altitude » ;
- coordonnées actuelles et nouvelles ;
- état : fichier modifiable ou non, sauvegarde, opération ;
- boutons « Prévisualiser », « Enregistrer dans l'original… », « Annuler », « Historique… »,
  « Restaurer… ».

**Prévisualisation obligatoire** : le fichier concerné, l'ancienne et la nouvelle position (sur la
carte et en chiffres), les champs modifiés, et deux phrases en clair : « Le fichier original sera
modifié » et « Une copie de sauvegarde sera créée dans … ». L'annulation laisse le fichier
strictement inchangé ; c'est vérifiable par son SHA-256.

**Historique** (phase 5) : dans la fiche, puis dans une vue globale (*Outils › Historique des
modifications*) avec la date, l'opération, les champs, les anciennes et nouvelles valeurs, le
statut, la sauvegarde et la restauration possible. Statuts du cahier : `PENDING`,
`BACKUP_CREATED`, `WRITING`, `VERIFIED`, `FAILED`, `RESTORED`, `RECOVERY_REQUIRED`.

## 7. Étapes, paquets d'essai et tests

Méthode de l'auteur : un **`.deb` d'essai** à chaque étape (`5.0.0~v5etapeN`), essayé par l'auteur
avant le commit ; **les tests à la fin**. Aucune fonction n'est annoncée terminée sans preuve.

| Étape | Contenu | Paquet d'essai |
|---|---|---|
| 1 | `iphotorlib/ecriture/` : autorisation (§ 3), ExifTool (version, appel), GPS (conversion, validation), journal ; **aucune écriture d'original possible** ; réécriture de CONTEXT § 2 | diagnostic ExifTool ; bouton « Localisation GPS… » qui inspecte seulement et donne la raison d'un refus |
| 2 | Sauvegardes et restauration (§ 4) | sauvegarde et restauration d'un JPEG sans changement de GPS |
| 3 | Écriture GPS (§ 5) et dialogue : saisie, carte, marqueur, prévisualisation | écriture réelle sur des JPEG de l'auteur, **choisis par lui, et non privés** |
| 4 | ~~Recherche d'adresse en ligne~~ → recherche de villes **hors ligne** (GeoNames), décision de l'auteur du 29/12 ; refus des bibliothèques Apple et des formats non validés, vérifiés à la main | |
| 5 | Historique (fiche et vue globale), reprise `RECOVERY_REQUIRED`, documentation ; fait le 30/12 | `5.0.0~v5etape5` |
| 6 | **Tests** et rapport final | **5.0.0** sur accord |

**Tests à écrire à l'étape 6**, sur des JPEG **générés** (jamais les photos privées de l'auteur) :
- **fonctionnels** :
  - ajouter, modifier, annuler, refuser ;
  - coordonnées invalides ;
  - fichier non autorisé, non sélectionné, en lecture seule ;
  - restaurer ;
  - erreur pendant l'écriture ;
- **intégrité** :
  - SHA-256 de la sauvegarde ;
  - GPS écrit, relu par deux lecteurs ;
  - autres métadonnées et MakerNotes ;
  - pixels et flux compressé ;
  - lisibilité ;
  - restauration exacte ;
- **sécurité** :
  - `../`, lien symbolique, lien physique ;
  - dossier dans une bibliothèque Apple ;
  - album virtuel ;
  - fichier remplacé entre l'inspection et l'écriture, modification concurrente ;
  - permission insuffisante ;
  - sauvegarde impossible, disque plein (petit système de fichiers monté en boucle ou `tmpfs` limité) ;
  - interruption simulée à chaque étape ;
  - tentative sans sauvegarde ou sans confirmation ;
- **non-régression** : toute la suite existante, et `snapshot()` des fichiers non sélectionnés
  (strictement inchangés).

Les simulations complètent ces tests sans les remplacer : ExifTool réel et fichiers réels sur disque.

**Livrables documentaires** (§ 10 du cahier), en fin d'étapes :
- `docs/architecture/READ_ONLY_WRITE.md`, `WRITE_SERVICE.md`, `BACKUP_AND_RESTORE.md`,
  `GPS_GEOTAGGING.md` ;
- `docs/security/WRITE_SECURITY.md` ;
- `docs/testing/WRITE_TEST_PLAN.md`, `WRITE_TEST_RESULTS.md` ;
- `docs/compatibility/IMAGE_FORMATS.md` ;
- README, CHANGELOG, guide des fonctionnalités, installation (`Suggests: libimage-exiftool-perl`,
  qui devient la condition du mode WRITE) ;
- `docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md`, avec la matrice à quatre états.

## 8. Ce qui ne change pas

- Toutes les fonctions actuelles, en lecture seule.
- Les bibliothèques iPhoto / Photos et leurs bases.
- Les garde-fous existants.
- Les caches, à part la mise à jour de la photo modifiée.
- Le schéma de `metadata.sqlite3`.
- Les performances de l'analyse.

Aucune nouvelle dépendance Python. ExifTool reste facultatif pour la lecture, et devient
nécessaire au seul mode WRITE.

## 9. Réponses de l'auteur (29/12/2026)

| # | Question | Réponse |
|---|---|---|
| 1 | Emplacement des sauvegardes | **Dossier choisi une fois** par disque, vérifié sur le même disque que la photo (§ 4) |
| 2 | `GPSVersionID` | **Accepté** : ajouté seulement quand la photo n'avait pas de bloc GPS ; c'est la seule différence admise en plus des champs demandés |
| 3 | Date de modification du fichier | **Conservée** (§ 5, points 7 et 9) |
| 4 | Géocodage | ~~Nominatim~~ : politique d'usage relue avant l'étape 4 (coupure « sans mise à jour du logiciel » exigée) ; **remplacé par une recherche de villes hors ligne (GeoNames)**, décision de l'auteur du 29/12 |
| 5 | Conservation des sauvegardes | **Toutes gardées** ; nettoyage à la main seulement, sur confirmation |
| 6 | Refus en V5 | **Liens physiques, fichiers d'un autre propriétaire et albums virtuels refusés** ; la fenêtre EXIF en donne la raison |

Le plan est complet ; **l'étape 1 commence sur l'accord de l'auteur.**
