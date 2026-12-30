# Write Service (`iphotorlib/ecriture/service.py`)

> Contrat du cahier des charges (§ 3.4) et noms Python. Séparation générale :
> [READ_ONLY_WRITE](READ_ONLY_WRITE.md).

## 1. Contrat

| Cahier | Python | Rôle |
|---|---|---|
| `inspectWritableFile` | `inspect_writable_file(path, ctx)` → `Ticket` | contrôles d'autorisation ; jeton gardé par le service, coordonnées actuelles, empreinte |
| `previewGpsChange` | `preview_gps_change(ticket_id, lat, lon, alt=None)` → `Preview` | valide les coordonnées ; champs qui seront écrits ; `GPSVersionID` créé ou non |
| `createBackup` | `create_backup(ticket_id, root, kind, planned, final_status)` → `Backup` | copie vérifiée et manifeste |
| `writeGpsMetadata` | `write_gps_metadata(ticket_id, lat, lon, alt, backup_root, confirmed, origin=None)` → `WriteResult` | sauvegarde, écriture, vérifications, remplacement, journal |
| `verifyGpsMetadata` | `verify_gps_metadata(before, after, point, meta_before)` | vérification complète d'un fichier écrit (`verification.verify`) |
| `restoreOriginal` | `plan_restore(manifest, ctx)` puis `restore_original(plan, confirmed)` | restauration octet pour octet, vérifiée |
| `getWriteHistory` | `get_write_history(path=None)` | opérations d'un fichier ou de toutes |
| — | `available()` | ExifTool présent et assez récent, plateforme |
| — | `backup_root_for`, `check_backup_root`, `suggest_backup_parent`, `adopt_backup_root` | dossier de sauvegarde du disque |
| — | `backups_of(path)` | sauvegardes d'un fichier, disponibles ou non |
| — | `validate_interrupted(op_id)`, `recovery_context(path, protected, backup_dirs)` | reprise après coupure |

Toutes les erreurs sont des `WriteRefused(code, message)` : codes stables (`erreurs.py`), messages
en français destinés à l'utilisateur. Les refus sont inscrits au journal (`REFUSED`).

## 2. Jeton

`inspect_writable_file` renvoie un `Ticket` :
- `id` : 32 caractères hexadécimaux tirés au hasard (`secrets`), connus du seul service ;
- `state` : `FileState` (chemin réel, périphérique, inode, taille, `mtime_ns`, SHA-256) ;
- `ctx`, version d'ExifTool, type de fichier, coordonnées actuelles, bloc GPS présent ou non,
  métadonnées lues avant (`exiftool -j -G1 -a -n`).

Le jeton vaut **30 minutes** (`TICKET_TTL`) et **un seul fichier**. Toute opération recontrôle
l'empreinte. Après une écriture ou une restauration, tous les jetons du fichier sont annulés : son
inode a changé.

## 3. `write_gps_metadata`, dans l'ordre

1. `confirmed` faux → `CONFIRMATION_ABSENTE` (rien n'est fait).
2. Jeton valide, empreinte inchangée (`FICHIER_MODIFIE` sinon), coordonnées valides
   (`COORDONNEES`).
3. Dossier de sauvegarde vérifié (même disque, dédié, hors du dossier ouvert et des
   bibliothèques).
4. **Sauvegarde** (`create_backup`, statut `PENDING` → `BACKUP_CREATED`), avec dans le manifeste
   `planned` : avant, après, champs, et l'origine de la position (`origin`, par exemple un parcours
   GPX).
5. Statut `WRITING` (avec `pid` et identifiant de démarrage, pour la reprise).
6. ExifTool écrit un **nouveau fichier** `.iphotor-ecriture-<op>.jpg` dans le dossier de la photo
   (`-o`, sans shell, délai de 120 s). L'original n'est jamais ouvert en écriture.
7. Empreinte de l'original recontrôlée (SHA-256 compris), **puis** vérification complète du
   temporaire (`verification.verify`), puis l'empreinte encore une fois.
8. Droits et date de modification de l'original reportés sur le temporaire, `fsync`.
9. Dernier contrôle de l'empreinte, `os.replace(temporaire, original)`, `fsync` du dossier.
10. **Vérification finale** : le fichier remplacé est comparé à la sauvegarde ; date conservée.
11. Manifeste `after` (SHA-256, taille, date, GPS, champs, rapport de vérification), statut
    `VERIFIED`.

En cas d'échec avant l'étape 9 : temporaire supprimé, statut `FAILED`, original intact, sauvegarde
gardée. Après l'étape 9 : statut `RECOVERY_REQUIRED` et message « restaurez-le depuis la
sauvegarde ». Une interruption brutale (coupure, `kill -9`) laisse `BACKUP_CREATED` ou `WRITING` :
voir [BACKUP_AND_RESTORE](BACKUP_AND_RESTORE.md), § 5.

## 4. Vérification d'un fichier écrit (`verification.py`)

- GPS relu par **ExifTool** et par **Pillow** (deux lecteurs indépendants) ; tolérance 1e-5° (≈ 1 m)
  et 5 cm d'altitude.
- **Toutes** les clés `exiftool -j -G1 -a -n` comparées avant et après. Différences admises :
  - champs GPS écrits (`GPS_FIELDS`, `ALT_FIELDS`) et leurs composites ;
  - `GPSVersionID` et, pour un JPEG sans EXIF, `ExifByteOrder`, `ResolutionUnit`, `XResolution`,
    `YResolution`, `YCbCrPositioning`, **seulement s'ils étaient absents** (`CREATED_IF_ABSENT`) ;
  - pointeurs d'images incorporées (`ThumbnailOffset`, `PreviewImageStart`…) **seulement si**
    l'image désignée est relue identique (SHA-256 de chaque image incorporée).
- Segments JPEG avant le SOS (sauf APP1 EXIF) et **flux compressé** à partir du SOS : identiques
  octet pour octet.
- **Pixels décodés**, dimensions, mode, profil ICC : identiques.
- Fichier lisible par Pillow et par ExifTool.

## 5. Journal (`journal.py`)

SQLite dans `~/.local/share/iphotor/ecriture/journal.sqlite3` : une ligne par opération (dernier
statut) et ses événements. Statuts : `PENDING`, `BACKUP_CREATED`, `WRITING`, `VERIFIED`, `FAILED`,
`RESTORED`, `RECOVERY_REQUIRED`, plus `REFUSED` pour une demande refusée avant toute action. Le
manifeste de chaque sauvegarde reste la référence ; le journal sert à l'historique et à la reprise.
