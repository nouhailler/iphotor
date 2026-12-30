# Rapport final — mode WRITE et GPS Geotagging (V5)

> Cahier des charges : [`reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md`](../../reports/write-gps/CAHIER_DES_CHARGES_WRITE_GPS.md), § 12.
> Audit et plan (phase 0, 29/12/2026) : [`docs/audit/`](../audit/).
> État au **30/12/2026** : version **5.0.0** préparée, pas encore publiée (étiquette et release sur accord de l'auteur).

## 1. Architecture finale

```
iphotor.py (interface Tk)                         iphotorlib/ecriture/ (sans Tk, seul à écrire)
GpsLocationDialog, GpsBatchDialog,     ─────►     service.py  ── autorisation.py, gps.py,
GpxGeotagWindow, WriteHistoryWindow,   demande    exiftool.py, sauvegarde.py, verification.py,
WriteRecoveryWindow, BackupRootDialog             journal.py, historique.py, erreurs.py
                                                  iphotorlib/gpxsync.py (calcul, lecture seule)
```

Détail : [READ_ONLY_WRITE](../architecture/READ_ONLY_WRITE.md),
[WRITE_SERVICE](../architecture/WRITE_SERVICE.md),
[BACKUP_AND_RESTORE](../architecture/BACKUP_AND_RESTORE.md),
[GPS_GEOTAGGING](../architecture/GPS_GEOTAGGING.md).

Aucune nouvelle dépendance Python. ExifTool (`libimage-exiftool-perl`, 13 ou plus) devient
nécessaire au seul mode WRITE ; il reste en `Suggests` du paquet. Aucune connexion Internet
ajoutée.

## 2. Séparation READ ONLY / WRITE

- La lecture seule reste le mode normal ; les garde-fous existants (`assert_outside`,
  `check_destination`, `_protected_roots`) sont inchangés.
- Seul `iphotorlib/ecriture/` peut écrire dans un original ; seul `exiftool.py` appelle ExifTool en
  écriture ; aucun autre module de `iphotorlib/` n'importe `ecriture`. **Vérifié par trois tests**
  (`Architecture`).
- L'interface ne transmet qu'une demande et un contexte ; le service refait tous les contrôles et
  délivre un jeton par fichier (30 min).

## 3. Fonctionnalités réellement implémentées

- Coordonnées GPS (latitude, longitude, altitude sur demande) d'**une photo** : carte, marqueur,
  zoom, recherche de villes hors ligne, saisie décimale ou DMS, dernière position, trois temps
  confirmés.
- Même position pour **une sélection** (500 au plus), photos déjà localisées laissées par défaut.
- **Parcours GPX** : une position par photo d'après son heure (interpolée, point le plus proche),
  fuseau, décalage de l'appareil, conseil de décalage, validation puis enregistrement ; essai
  `--gpx` sans interface.
- Sauvegarde vérifiée de chaque original, dossier de sauvegarde par disque (créé ou choisi).
- Vérification complète de chaque fichier écrit, avant et après le remplacement.
- Restauration exacte depuis la fenêtre GPS, l'historique ou la reprise.
- Historique global et par fichier ; fiche de la visionneuse ; origine de la position.
- Reprise après coupure : opérations à vérifier, diagnostic par empreintes, validation, rangement
  des temporaires.
- Désactivation propre sans ExifTool ou hors Linux.

## 4. Matrice

| Fonctionnalité | État | Preuve |
|---|---|---|
| Inspection et refus motivés (chemin, liens, bibliothèques Apple, droits, disque, format) | **FONCTIONNEL ET VÉRIFIÉ** | `test_write_gps` : `Fonctionnels`, `Securite`, `Formats`, `DisquePlein` |
| Écriture GPS d'un JPEG (ajout, modification, altitude) | **FONCTIONNEL ET VÉRIFIÉ** | `Fonctionnels`, `Integrite` (7 variantes) ; essais de l'auteur sur ses JPEG Nikon (29/12) : premier refus par la vérification (vignette déplacée), corrigé ; aucun défaut signalé ensuite |
| Préservation : métadonnées non ciblées, MakerNotes, orientation, ICC, pixels, flux compressé, vignette | **FONCTIONNEL ET VÉRIFIÉ** sur JPEG générés ; MakerNotes d'appareil vus par l'auteur seulement | `Integrite` |
| Sauvegarde vérifiée, dossier dédié par disque | **FONCTIONNEL ET VÉRIFIÉ** | `Integrite`, `Securite.test_sauvegarde_*`, `DisquePlein` |
| Restauration exacte | **FONCTIONNEL ET VÉRIFIÉ** | `Fonctionnels.test_restaurer_*`, `Integrite`, `test_gui_write` |
| Détection d'un fichier remplacé ou modifié (avant, pendant) | **FONCTIONNEL ET VÉRIFIÉ** | `Securite` |
| Disque plein, disque en lecture seule | **FONCTIONNEL ET VÉRIFIÉ** (tmpfs réel) | `DisquePlein` |
| Interruption brutale et reprise | **FONCTIONNEL ET VÉRIFIÉ** (`SIGKILL` réel à trois moments) | `InterruptionBrutale`, `test_gui_write` |
| Interface « Localisation GPS » (une photo, une sélection) | **FONCTIONNEL ET VÉRIFIÉ** (écran virtuel, ExifTool réel) ; essayé par l'auteur | `test_gui_write` |
| Historique, fiche, restauration depuis l'historique | **FONCTIONNEL ET VÉRIFIÉ** | `test_gui_write` |
| Géolocalisation par un parcours GPX | **FONCTIONNEL ET VÉRIFIÉ** sur GPX et JPEG générés | `test_gpxsync`, `test_gui_gpx`, `test_gui_gpx_ecriture` |
| Recherche de villes hors ligne | **FONCTIONNEL ET VÉRIFIÉ** sur une base fictive au schéma GeoNames | `test_gui_write` (4 contrôles) ; vraie base essayée le 29/12 (≈ 30 ms par recherche) |
| Carte avec ses vraies tuiles | **IMPLÉMENTÉ MAIS NON VÉRIFIÉ** par Claude (tests sans tuiles) ; utilisée par l'auteur | — |
| Choix du dossier de sauvegarde au premier usage (fenêtre) | **IMPLÉMENTÉ MAIS NON VÉRIFIÉ** par la suite (le test fournit le dossier) ; essayé par l'auteur | — |
| Formats autres que JPEG (TIFF, HEIC, DNG, RAW) | **NON IMPLÉMENTÉ** : refusés, vérifié | `Formats` |
| Recherche d'adresse en ligne | **NON IMPLÉMENTÉ** (décision de l'auteur) | — |
| Windows, macOS | **NON IMPLÉMENTÉ** : refus `PLATEFORME` | — |

## 5. Formats compatibles et validés

**JPEG seulement** (`.jpg`, `.jpeg`, `.jpe`), reconnu par son contenu. Tous les autres sont refusés,
ainsi qu'un JPEG à l'extension trompeuse. Détail : [IMAGE_FORMATS](../compatibility/IMAGE_FORMATS.md).

## 6. Résultats des tests de sécurité

Voir [WRITE_TEST_RESULTS](../testing/WRITE_TEST_RESULTS.md) : tous les cas du cahier (§ 8) sont
couverts et réussis, dont la traversée de chemin, les liens, le fichier remplacé, la modification
concurrente, les permissions, la sauvegarde impossible, le disque plein, l'interruption brutale, la
tentative sans sauvegarde et sans confirmation. Tableau des menaces :
[WRITE_SECURITY](../security/WRITE_SECURITY.md).

## 7. Résultats des tests d'intégrité

Sept variantes de JPEG : pour chacune, SHA-256 de la sauvegarde, GPS relu par deux lecteurs,
métadonnées non ciblées (MakerNotes octet pour octet), pixels décodés et flux compressé, lisibilité,
restauration exacte. Toutes réussies.

## 8. Sauvegardes et restaurations

Chaque écriture des tests crée une sauvegarde dont le SHA-256 est égal à l'original ; chaque
restauration rend un fichier dont le SHA-256 est égal à l'original, date de modification comprise.
Une sauvegarde altérée empêche la restauration. Aucune sauvegarde n'est jamais effacée.

## 9. Préservation des photographies

Pas de recompression : le flux compressé (à partir du SOS) et les segments JPEG hors EXIF sont
identiques octet pour octet ; les pixels décodés aussi. Seuls changent les champs GPS (et
`GPSVersionID` s'il n'y avait pas de bloc GPS, accepté par l'auteur) ; les pointeurs d'images
incorporées peuvent bouger, à condition que les images soient relues identiques. La date de
modification du fichier est conservée.

## 10. Apple Photos

- Les bibliothèques iPhoto, Photos et Aperture ne sont **jamais** modifiées, même ouvertes comme
  dossier : tout fichier sous un dossier qui en a les signes est refusé (`BIBLIOTHEQUE_APPLE`).
- Une modification d'un JPEG indépendant n'est **pas** répercutée dans Apple Photos ; iphotor ne le
  prétend nulle part.

## 11. Limites

- JPEG seulement ; Linux (Debian 13) seulement.
- MakerNotes d'appareils réels non reproduits par les tests automatiques (bloc opaque généré) ;
  seuls les essais de l'auteur sur ses JPEG Nikon les ont rencontrés.
- Aucun échantillon HEIC, DNG ou RAW réel.
- Recherche de villes : un nom par ville (pas de noms français alternatifs).
- Fenêtre de quelques millisecondes entre le dernier contrôle d'empreinte et le remplacement ; la
  vérification finale et la sauvegarde la couvrent.
- Dossiers synchronisés (Nextcloud, Dropbox…) non essayés.
- Tests d'interface dans un écran virtuel, sans tuiles de carte.

## 12. Fonctionnalités restantes

- Activer d'autres formats après validation sur des fichiers réels (TIFF, HEIC, DNG, RAW).
- Noms alternatifs de GeoNames pour la recherche de villes.
- Test automatique de la fenêtre de choix du dossier de sauvegarde.
- Windows et macOS (décision de l'auteur : à voir plus tard).

## 13. Installation et utilisation

```bash
sudo apt install libimage-exiftool-perl
```

Puis, dans iphotor : *Explorer un dossier*, ouvrir une photo, « Localisation GPS » ; ou
sélectionner des photos, bouton « GPS » ; ou *Outils › Géolocaliser avec un parcours GPX…*.
*Outils › Historique des modifications* pour revoir et restaurer. Guide :
[guide-fonctionnalites.md](../guide-fonctionnalites.md).

## 14. Migrations

- Aucune migration des bases existantes (`metadata.sqlite3` inchangée dans son schéma).
- Nouveau fichier : `~/.local/share/iphotor/ecriture/journal.sqlite3`, créé à la première écriture.
- Nouveaux réglages (`write_backup_dirs`, `gps_last`, `gps_map_view`, `gpx_last`, `gpx_opts`), lus
  avec des valeurs par défaut : un ancien fichier de réglages reste valable.

## 15. Preuves

Commandes, nombre de tests et résultats : [WRITE_TEST_RESULTS](../testing/WRITE_TEST_RESULTS.md).
Exemples de fichiers réellement traités : JPEG générés par les tests (aucune photo privée) ; essais
de l'auteur sur ses propres JPEG Nikon, rapportés dans `CONTEXT.md` (§ 8.12).
