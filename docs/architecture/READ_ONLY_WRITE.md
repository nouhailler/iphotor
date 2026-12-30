# Séparation READ ONLY / WRITE (5.0)

> Cahier des charges : [`reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md`](../../reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md), § 3.
> Plan suivi : [`docs/audit/WRITE_IMPLEMENTATION_PLAN.md`](../audit/WRITE_IMPLEMENTATION_PLAN.md).
> Voir aussi : [WRITE_SERVICE](WRITE_SERVICE.md), [BACKUP_AND_RESTORE](BACKUP_AND_RESTORE.md),
> [GPS_GEOTAGGING](GPS_GEOTAGGING.md), [WRITE_SECURITY](../security/WRITE_SECURITY.md).

## 1. Principe

**La lecture seule reste le mode normal.** iphotor ne modifie jamais :
- les bibliothèques iPhoto et Photos, leurs bases SQLite, leurs aperçus et leurs originaux, même
  quand un de leurs dossiers est ouvert comme un dossier ordinaire ;
- les albums virtuels, les historiques, les dossiers de sauvegarde ;
- aucun fichier qui ne soit pas un JPEG d'un dossier ouvert par « Explorer un dossier ».

**Le mode WRITE** est une capacité séparée, demandée explicitement photo par photo. Il fait une
seule chose : **ajouter ou corriger les coordonnées GPS** (latitude, longitude, et l'altitude sur
demande) dans un JPEG du mode dossier. Chaque écriture suit le même chemin :
1. inspection du fichier par le service (refus motivé si nécessaire) ;
2. prévisualisation (champs, ancienne et nouvelle valeur) ;
3. confirmation de l'utilisateur ;
4. sauvegarde vérifiée de l'original ;
5. écriture dans un fichier temporaire, vérification complète, remplacement, nouvelle vérification ;
6. inscription au journal.

## 2. Où est le code

```
iphotor.py (interface Tk)                       iphotorlib/ecriture/ (sans Tk)
──────────────────────────                      ─────────────────────────────────────────────
GpsLocationDialog   (une photo)                 service.py       WriteService : seul point d'entrée
GpsBatchDialog      (une sélection)   ─────►    autorisation.py  contrôle du chemin et du fichier
GpxGeotagWindow     (parcours GPX)              exiftool.py      seul appel d'ExifTool en écriture
WriteHistoryWindow  (historique)                gps.py           conversion et validation
WriteRecoveryWindow (opérations à vérifier)     sauvegarde.py    copie, manifeste, restauration
BackupRootDialog    (dossier de sauvegarde)     verification.py  relecture complète d'un fichier écrit
                                                journal.py       SQLite : opérations et statuts
iphotorlib/gpxsync.py (lecture seule)           historique.py    libellés, reprise après coupure
                                                erreurs.py       codes de refus stables
```

Règles, vérifiées par des tests (`tests/test_write_gps.py`, classe `Architecture`) :
- **seul `iphotorlib/ecriture/exiftool.py` appelle ExifTool en écriture** (`-o`, jamais
  `-overwrite_original`) ;
- **aucun autre module de `iphotorlib/` n'importe `iphotorlib.ecriture`** : le moteur de lecture et
  `gpxsync` n'ont aucun moyen d'écrire ;
- l'interface n'appelle jamais `exiftool.write_gps` ni `sauvegarde.restore` : elle passe par
  `WriteService`, qui refait tous ses contrôles.

## 3. Ce que l'interface transmet, et ce qu'elle ne peut pas décider

L'interface fournit un `autorisation.Context` :
- `mode_folder` : la photo est affichée en mode dossier ;
- `folder_root` : racine du dossier ouvert ;
- `protected` : bibliothèques connues et autres sources consultées ;
- `backup_dirs` : dossiers de sauvegarde retenus.

Ce contexte n'est **jamais cru sur parole** : le service vérifie le chemin réel, les liens, les
bibliothèques Apple au-dessus du fichier, le format par son contenu, les droits et le disque. Un
contexte incomplet ne peut que provoquer un refus, jamais une autorisation. Un chemin seul ne vaut
pas autorisation : il faut un **jeton** délivré par `inspect_writable_file`, valable 30 minutes,
pour un fichier dont l'empreinte (périphérique, inode, taille, date, SHA-256) n'a pas changé.

## 4. Désactivation propre

- **Sans ExifTool** (paquet `libimage-exiftool-perl`) ou avec une version trop ancienne (< 13.0),
  `WriteService.available()` renvoie la raison ; toute inspection est refusée
  (`EXIFTOOL_ABSENT` / `EXIFTOOL_VERSION`). Le reste d'iphotor fonctionne normalement.
- **Hors Linux**, le mode WRITE est refusé (`PLATEFORME`) : la V5 ne vise que Debian 13.
- Sans journal (aucune écriture faite), rien n'est créé au démarrage.

## 5. Ce qui reste en lecture seule, même en mode dossier

| Élément | Raison |
|---|---|
| TIFF, HEIC, DNG, RAW, PNG, WebP, vidéos | formats non validés ([IMAGE_FORMATS](../compatibility/IMAGE_FORMATS.md)) |
| JPEG dont l'extension n'est pas `.jpg`, `.jpeg` ou `.jpe` | ExifTool refuserait de l'écrire |
| Fichier dans une bibliothèque Apple, à n'importe quelle profondeur | protection Apple Photos |
| Lien symbolique (le fichier ou un dossier parent), lien physique | le même contenu serait modifié ailleurs |
| Fichier d'un autre propriétaire, sans droit d'écriture, dossier non inscriptible, disque en lecture seule | droits |
| Fichier d'un dossier de sauvegarde d'iphotor | les sauvegardes ne sont jamais modifiées |
| Photo d'un album virtuel | ses éléments ne sont pas des fichiers d'un dossier ouvert |

## 6. Barre d'état

- bibliothèque : « Lecture seule · par conception » ;
- dossier : « Lecture seule · sauf GPS sur demande » ;
- après une coupure : « N opérations à vérifier » (fenêtre *Opérations à vérifier*).
