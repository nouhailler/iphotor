# Sauvegardes et restauration (`iphotorlib/ecriture/sauvegarde.py`, `historique.py`)

## 1. Dossier de sauvegarde

- **Un dossier par disque**, choisi ou créé une fois (fenêtre *Dossier de sauvegarde*), puis
  retenu (`Settings.write_backup_dirs`). iphotor propose un emplacement : la racine du disque
  externe, sinon le dossier personnel, sinon le dossier qui contient le dossier ouvert, avec un
  sous-dossier « Sauvegardes iphotor ».
- Le service vérifie (`check_backup_root`) que le dossier :
  - est sur **le même système de fichiers** que la photo (`st_dev`) ;
  - est inscriptible, sans lien symbolique ;
  - n'est ni dans le dossier ouvert, ni au-dessus de lui, ni dans une bibliothèque Apple ou une
    autre source consultée ;
  - est un **espace dédié** : vide, ou déjà marqué par iphotor (`SAUVEGARDE_NON_DEDIE` sinon).
- Un marqueur `.iphotor-sauvegardes` est posé à sa racine. **Tout fichier situé sous ce marqueur
  est refusé à l'écriture**, même si les réglages sont perdus, même si ce dossier est ouvert comme
  dossier.
- Un disque débranché rend ses sauvegardes indisponibles : l'historique le montre, et rien n'est
  écrit ni restauré sur ce disque.

## 2. Contenu

```
<dossier de sauvegarde>/AAAA/MM/<identifiant d'opération>/
    original.jpg       copie complète de l'original (droits 600)
    manifeste.json     version 1 : photo (chemin, SHA-256, taille, dates, droits), sauvegarde,
                       metadata_before, planned (avant, après, champs, origine), after (état écrit
                       et vérifié), restorations
```

Les sauvegardes ne sont **jamais effacées** par iphotor (décision de l'auteur, 29/12/2026) ; le
nettoyage se fait à la main.

## 3. Création, dans l'ordre

1. Place libre vérifiée : taille de la photo + 8 Mo (`DISQUE_PLEIN` sinon, avant toute copie).
2. Dossier de l'opération créé (`O_EXCL` pour les fichiers).
3. Copie par blocs dans un temporaire, `fsync`, renommage en `original.jpg`, `fsync` du dossier.
4. Relecture : taille et SHA-256 égaux à ceux de l'original ; sinon `SAUVEGARDE_ECHEC`.
5. Manifeste écrit dans un temporaire, `fsync`, `os.replace`.
6. Si quoi que ce soit échoue (disque plein pendant la copie, droits…), **retour en arrière** : le
   dossier de l'opération est retiré, rien n'est laissé à moitié, l'original n'est pas touché.

L'écriture GPS n'est autorisée qu'après l'étape 5.

## 4. Restauration

1. `plan_restore` : sauvegarde présente, SHA-256 égal au manifeste (`SAUVEGARDE_INVALIDE` sinon) ;
   état actuel du fichier comparé à la sauvegarde (`identical`) et à l'état écrit par iphotor
   (`matches_written`) ; `changed_since` avertit d'une modification faite depuis par un autre
   programme.
2. Confirmation explicite (`CONFIRMATION_ABSENTE` sinon).
3. Copie dans `.iphotor-restauration-<op>.jpg` (même dossier que la photo), droits et date
   d'origine, `fsync`, contrôle que le fichier n'a pas changé depuis le plan, `os.replace`.
4. SHA-256 final égal à celui de l'original ; restauration notée au manifeste ; statut `RESTORED`.
5. La sauvegarde est gardée.

## 5. Reprise après une coupure (`historique.py`)

Au démarrage (1,5 s après, en arrière-plan), `mark_interrupted` cherche les opérations restées
`PENDING`, `BACKUP_CREATED` ou `WRITING` dont le processus est mort (ou qui datent d'un autre
démarrage de l'ordinateur) et les passe en **`RECOVERY_REQUIRED`** (`INTERROMPUE`). **Rien n'est
supposé intact.** `diagnose` compare le SHA-256 du fichier à la sauvegarde et à l'état écrit, et
cherche les temporaires laissés :

| État constaté | Proposition |
|---|---|
| fichier identique à l'original (sauvegarde) | classer l'opération (`FAILED`) ; ranger le temporaire laissé près de la sauvegarde (`temporaire-interrompu.jpg`), sans rien effacer |
| fichier égal à l'état écrit et vérifié | classer (`VERIFIED`) |
| fichier différent de l'original | « Vérifier et valider » (vérification complète contre la sauvegarde, date comprise) ou « Restaurer l'original » |
| fichier absent ou sauvegarde indisponible | laisser à vérifier |

Une opération classée seule l'est **seulement quand les empreintes le prouvent** (`settle`). Une
opération dont le processus est encore vivant n'est jamais touchée.

Fenêtre *Opérations à vérifier* : ouverte au démarrage s'il y a quelque chose à décider, et depuis
la barre d'état (« N opérations à vérifier ») ou l'historique.

## 6. Historique

*Outils › Historique des modifications* et bouton « Historique des modifications… » de la fiche
de la visionneuse : date, opération (« Coordonnées GPS », « Coordonnées GPS (parcours GPX) »,
« Restauration de l'original »), fichier, champs, valeurs avant et après, statut, sauvegarde,
origine, étapes ; restauration depuis l'opération choisie. La fiche de la photo montre les mêmes
informations pour sa dernière modification.
