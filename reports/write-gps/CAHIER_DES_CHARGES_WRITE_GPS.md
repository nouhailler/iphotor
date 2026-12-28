# IPHOTOR — Évolution READ ONLY / WRITE et GPS Geotagging

> [!NOTE]
> Cahier des charges remis par l'auteur le **28/12/2026 au soir**, comme programme du **29/12/2026**.
> Texte de l'auteur reproduit tel quel ; seuls les titres ont été mis en forme Markdown. Rien n'a été
> commencé le 28/12. Points à éclaircir avec l'auteur avant la phase 0 : CONTEXT.md § 8.12.

Cahier des charges d'implémentation pour Codex

Tu interviens sur le dépôt existant iPhotor :
https://github.com/nouhailler/iphotor

L'objectif est de faire évoluer iPhotor pour permettre la modification sélective des métadonnées EXIF de photographies, notamment leurs coordonnées GPS, tout en conservant le fonctionnement actuel en lecture seule.

Cette évolution doit être réalisée avec une exigence élevée de sécurité, de préservation des originaux, de fiabilité et de compatibilité avec les bibliothèques photographiques existantes.

## 1. DÉCISIONS FONCTIONNELLES NON NÉGOCIABLES

Les décisions suivantes sont validées et ne doivent pas être remises en question sans justification technique majeure.

### 1.1 Deux capacités clairement séparées

READ ONLY — fonctionnement par défaut

* Toutes les fonctionnalités actuelles de lecture restent disponibles.
* Aucune modification des fichiers photographiques.
* Aucune écriture automatique de métadonnées.
* Aucune modification des originaux pendant l'indexation, l'analyse, la consultation ou la génération des aperçus.
* Le fonctionnement existant doit être préservé.

WRITE — modification explicite

* Activé uniquement lorsqu'une action de modification est demandée.
* Autorisation limitée aux fichiers sélectionnés individuellement par l'utilisateur.
* Aucune autorisation globale ou récursive sur une bibliothèque.
* Écriture directement dans les fichiers originaux.
* Création obligatoire d'une sauvegarde vérifiée avant toute modification.
* Vérification des métadonnées après écriture.
* Possibilité de restaurer exactement le fichier initial.

### 1.2 Première fonctionnalité WRITE

Développer prioritairement :

GPS GEOTAGGING — Modification des coordonnées GPS EXIF d'une photographie.

Fonctions attendues :

* Ajouter des coordonnées GPS absentes.
* Modifier des coordonnées GPS existantes.
* Positionner un marqueur sur une carte interactive.
* Rechercher une adresse ou un lieu.
* Saisir manuellement latitude et longitude.
* Gérer éventuellement l'altitude.
* Prévisualiser les changements.
* Enregistrer dans le fichier original.
* Vérifier les métadonnées après écriture.
* Restaurer l'original depuis sa sauvegarde.

### 1.3 Périmètre initial des formats

* JPEG / JPG : priorité V1.
* TIFF : après validation.
* HEIC / HEIF : après tests spécifiques.
* DNG et RAW : après validation par format et constructeur.
* Vidéos : hors périmètre initial.

Un format non validé reste accessible en READ ONLY, mais l'écriture doit être refusée.

## 2. PHASE 0 — AUDIT PRÉALABLE OBLIGATOIRE

Avant toute modification, réaliser un audit complet du dépôt.

Ne modifier aucun code pendant cette phase.

Identifier précisément :

1. L'architecture générale d'iPhotor.
2. Les langages, frameworks et dépendances.
3. Le fonctionnement du moteur READ ONLY.
4. Les mécanismes d'accès aux fichiers et bibliothèques.
5. Le système d'identification des photographies.
6. La gestion des chemins et permissions.
7. Les composants d'extraction EXIF.
8. Les éventuels mécanismes de cache.
9. Les bases de données utilisées.
10. La gestion des bibliothèques Apple Photos.
11. Les tests automatisés et les outils de validation.
12. Les mécanismes d'installation et de distribution.

Examiner particulièrement :

* Les accès aux fichiers originaux.
* Les accès aux aperçus et miniatures.
* Les chemins des bibliothèques.
* Les éventuels liens symboliques.
* Les éventuelles opérations de copie ou de déplacement.
* Les mécanismes d'indexation et de rafraîchissement des métadonnées.

Livrables obligatoires

Créer :

* `docs/audit/WRITE_ARCHITECTURE_AUDIT.md`
* `docs/audit/EXISTING_READ_ONLY_ARCHITECTURE.md`
* `docs/audit/WRITE_IMPLEMENTATION_PLAN.md`

Le rapport doit distinguer :

* Fonctionnalités existantes et vérifiées.
* Fonctionnalités existantes mais non vérifiées.
* Composants réutilisables.
* Composants à adapter.
* Composants à créer.
* Risques techniques.
* Incompatibilités éventuelles.

Ne pas inventer une architecture cible qui ne correspondrait pas à la réalité du dépôt.

À la fin de cette phase, présenter les conclusions et le plan d'implémentation avant de commencer les modifications.

## 3. PHASE 1 — ARCHITECTURE READ ONLY / WRITE

Construire une séparation stricte entre lecture et écriture.

### 3.1 ReadOnly Engine

Conserver le moteur actuel et garantir :

* La lecture des photographies.
* L'extraction EXIF.
* L'indexation.
* La recherche.
* Les collections.
* Les cartes et visualisations.
* Toutes les fonctionnalités existantes.

Le moteur READ ONLY ne doit pas disposer d'une capacité d'écriture sur les photographies.

Ne pas lui ajouter de méthode de modification simplement pour faciliter le développement.

### 3.2 Write Service

Créer un service indépendant responsable exclusivement des opérations de modification autorisées.

Il doit gérer :

* L'inspection des fichiers.
* La vérification des autorisations.
* La validation des demandes.
* La création des sauvegardes.
* L'écriture des métadonnées.
* La vérification après écriture.
* La restauration.
* La journalisation.

L'interface ne doit jamais écrire directement dans les fichiers.

Elle doit transmettre une demande structurée au Write Service.

### 3.3 Contrôle strict des chemins

Le service doit :

* Résoudre les chemins réels avant toute opération.
* Vérifier l'appartenance du fichier à une racine autorisée.
* Empêcher les sorties de périmètre par `../`.
* Refuser les liens symboliques permettant de contourner les autorisations.
* Contrôler les permissions.
* Vérifier que le fichier est toujours celui sélectionné.
* Détecter les modifications externes entre la lecture et l'écriture.
* Ne jamais accepter un chemin arbitraire fourni par le client comme preuve d'autorisation.

Les autorisations doivent être contrôlées côté serveur, jamais uniquement dans l'interface.

### 3.4 Contrat du service

Définir des opérations indépendantes de l'interface :

* `inspectWritableFile`
* `previewGpsChange`
* `createBackup`
* `writeGpsMetadata`
* `verifyGpsMetadata`
* `restoreOriginal`
* `getWriteHistory`

Adapter leur implémentation à la stack réelle du projet.

Prévoir des validations strictes des entrées et des erreurs structurées.

### 3.5 Sécurité d'exécution

Utiliser ExifTool comme moteur de métadonnées lorsque sa compatibilité est confirmée.

Site officiel : https://exiftool.org/

L'appel doit utiliser une invocation sécurisée de processus :

* Arguments séparés.
* Aucun passage par un shell avec concaténation de chaînes.
* Aucune commande libre fournie par l'utilisateur.
* Gestion des délais d'exécution.
* Gestion des erreurs et codes de retour.
* Vérification de la version et de la disponibilité de l'outil.

Ne jamais faire confiance à la seule sortie de la commande : relire les métadonnées après écriture.

### 3.6 Critères de validation de la phase 1

* READ ONLY conserve son comportement.
* Aucune écriture possible en READ ONLY.
* Le Write Service est indépendant.
* Une demande d'écriture non autorisée est systématiquement rejetée.
* Les chemins malveillants sont rejetés.
* Les liens symboliques dangereux sont rejetés.
* Les fichiers non sélectionnés ne peuvent pas être modifiés.
* Les erreurs sont journalisées.

Créer des tests automatisés prouvant ces propriétés.

Ne pas passer à la phase 2 tant que les tests critiques ne sont pas concluants.

## 4. PHASE 2 — BACKUP MANAGER ET INTÉGRITÉ

Développer un gestionnaire de sauvegardes indépendant.

### 4.1 Sauvegarde obligatoire

Avant toute écriture :

1. Lire le fichier original.
2. Calculer son hash SHA-256.
3. Capturer les métadonnées initiales utiles.
4. Créer une copie complète de l'original.
5. Vérifier la taille et le hash de la copie.
6. Enregistrer le manifeste de sauvegarde.
7. Autoriser ensuite seulement la modification.

Une sauvegarde non vérifiée interdit toute écriture.

### 4.2 Organisation des sauvegardes

Prévoir une organisation centralisée, distincte des répertoires photographiques indexés.

Exemple indicatif :

`backups/metadata/YYYY/MM/operation-id/`

Chaque opération conserve :

* La sauvegarde originale.
* Le manifeste JSON.
* L'identifiant de la photo.
* Le chemin initial.
* Le hash initial.
* La date.
* Les métadonnées avant modification.
* Les métadonnées après modification.
* Le résultat de la vérification.

Adapter l'emplacement à l'architecture existante.

Ne pas stocker les sauvegardes dans un dossier susceptible d'être réindexé comme une nouvelle collection de photographies.

### 4.3 Écriture et remplacement sécurisés

Étudier la stratégie la plus fiable pour chaque format.

Lorsque possible :

* Écrire dans un fichier temporaire.
* Vérifier le résultat temporaire.
* Préserver les permissions et attributs nécessaires.
* Vérifier que l'original n'a pas changé depuis le début de l'opération.
* Remplacer l'original de manière contrôlée.

Ne pas prétendre garantir une atomicité universelle.

Gérer les cas de fichiers ouverts, liens physiques, permissions, erreurs disque et interruptions.

### 4.4 Restauration

Développer une restauration qui :

* Vérifie la présence de la sauvegarde.
* Vérifie son hash.
* Demande une confirmation.
* Vérifie l'état actuel du fichier.
* Restaure le fichier initial.
* Vérifie le hash final.
* Journalise la restauration.

La restauration doit restituer exactement les octets du fichier sauvegardé.

### 4.5 Critères de validation

Tester :

* Sauvegarde réussie.
* Sauvegarde incomplète.
* Hash incorrect.
* Disque plein.
* Permission insuffisante.
* Fichier verrouillé.
* Interruption pendant une opération.
* Restauration réussie.
* Restauration impossible.
* Détection d'une modification externe.

## 5. PHASE 3 — GPS GEOTAGGING INDIVIDUEL

Développer la première fonctionnalité métier WRITE.

### 5.1 Interface

Ajouter dans la fiche photographique une section :

Localisation GPS

Elle doit présenter :

* Une carte interactive.
* Un marqueur déplaçable.
* Une recherche d'adresse.
* La latitude.
* La longitude.
* L'altitude facultative.
* Les coordonnées actuelles.
* Les nouvelles coordonnées.
* Le statut de compatibilité du fichier.
* L'état de sauvegarde.
* L'état de l'opération.

Prévoir les actions :

* Modifier la localisation.
* Prévisualiser.
* Enregistrer dans le fichier original.
* Annuler.
* Consulter l'historique.
* Restaurer une version antérieure.

Respecter l'identité visuelle actuelle d'iPhotor.

Ne pas créer une interface indépendante qui ne s'intègre pas au reste de l'application.

### 5.2 Conversion GPS

Gérer correctement :

* Coordonnées décimales.
* Degrés, minutes et secondes.
* Références Nord / Sud.
* Références Est / Ouest.
* Altitude et référence d'altitude.

Valider :

* Latitude entre -90 et +90.
* Longitude entre -180 et +180.
* Valeurs numériques finies.
* Cohérence entre signe et référence.
* Précision de conversion.

### 5.3 Champs EXIF autorisés

Pour la première version :

* `GPSLatitude`
* `GPSLatitudeRef`
* `GPSLongitude`
* `GPSLongitudeRef`

Champs facultatifs, uniquement si l'utilisateur le demande :

* `GPSAltitude`
* `GPSAltitudeRef`

Ne pas modifier automatiquement :

* `GPSDateStamp`
* `GPSTimeStamp`
* `GPSImgDirection`
* Les autres champs EXIF.
* Les MakerNotes.
* Les métadonnées IPTC/XMP non concernées.

Ne jamais supprimer globalement les métadonnées GPS avant de les réécrire sans nécessité technique démontrée.

### 5.4 Prévisualisation obligatoire

Avant validation, afficher clairement :

* La localisation actuelle.
* La nouvelle localisation.
* Les champs qui seront modifiés.
* Le fichier concerné.
* Le fait que l'original sera modifié.
* Le fait qu'une sauvegarde sera créée.

Demander une confirmation explicite.

L'annulation doit laisser le fichier strictement inchangé.

### 5.5 Processus d'écriture

Respecter cet ordre :

1. Contrôler l'autorisation.
2. Vérifier le format.
3. Contrôler les coordonnées.
4. Vérifier que le fichier n'a pas changé.
5. Créer la sauvegarde.
6. Vérifier la sauvegarde.
7. Préparer l'écriture.
8. Écrire les champs GPS autorisés.
9. Relire les métadonnées.
10. Comparer les coordonnées attendues et réelles.
11. Vérifier les métadonnées non ciblées.
12. Enregistrer le résultat.
13. Actualiser la fiche et la carte.

Un résultat ne peut être déclaré réussi qu'après vérification.

## 6. PHASE 4 — BIBLIOTHÈQUES ET COMPATIBILITÉ

### 6.1 Protection Apple Photos

Identifier précisément les ressources gérées par Apple Photos.

Ne jamais modifier directement :

* `Photos.sqlite`.
* Les bases de données internes.
* Les aperçus.
* Les fichiers internes non destinés à l'édition.

Distinguer :

* Les fichiers indépendants.
* Les originaux exportés.
* Les ressources gérées directement par une bibliothèque Photos.

L'écriture directe doit être désactivée par défaut pour les ressources gérées par Photos lorsque leur statut ou leur mode d'accès n'est pas suffisamment sûr.

Ne pas prétendre qu'une modification externe sera automatiquement répercutée dans Apple Photos.

Documenter les limites et les conséquences possibles.

### 6.2 Formats

Activer uniquement les formats réellement testés.

Commencer par JPEG.

Étendre ensuite aux autres formats selon les résultats obtenus avec ExifTool.

La détection doit se baser sur le format réel et les capacités d'écriture, pas uniquement sur l'extension.

### 6.3 Préservation de l'image

Aucune opération GPS ne doit recomprimer ou transformer les pixels.

Vérifier :

* Résolution.
* Orientation.
* Profil ICC.
* Métadonnées EXIF non ciblées.
* MakerNotes.
* Lisibilité du fichier.
* Contenu image décodé.

Ne pas se limiter à une comparaison de hash du fichier complet, puisque les métadonnées modifiées changent nécessairement ce hash.

## 7. PHASE 5 — HISTORIQUE ET RESTAURATION DANS L'INTERFACE

Intégrer les opérations WRITE dans iPhotor.

La fiche photo doit afficher :

* La date de modification.
* Le type d'opération.
* Les champs modifiés.
* Les anciennes valeurs.
* Les nouvelles valeurs.
* Le statut de vérification.
* La présence d'une sauvegarde.
* La disponibilité d'une restauration.

Prévoir une vue d'historique globale.

Les statuts doivent être explicites :

* `PENDING`
* `BACKUP_CREATED`
* `WRITING`
* `VERIFIED`
* `FAILED`
* `RESTORED`
* `RECOVERY_REQUIRED`

Les opérations interrompues doivent pouvoir être identifiées et traitées sans supposer que l'original est intact.

## 8. PLAN DE TESTS OBLIGATOIRE

Créer un jeu de fichiers de test réalistes.

Inclure :

* JPEG sans GPS.
* JPEG avec GPS.
* JPEG avec EXIF complet.
* JPEG avec orientation.
* JPEG avec MakerNotes.
* TIFF.
* HEIC.
* DNG.
* RAW de plusieurs constructeurs lorsque disponibles.

Les formats non supportés ne doivent pas être artificiellement déclarés compatibles.

Tests fonctionnels

* Ajouter des coordonnées.
* Modifier des coordonnées existantes.
* Annuler une opération.
* Refuser une opération.
* Saisir des coordonnées invalides.
* Tenter une écriture sur un fichier non autorisé.
* Modifier un fichier non sélectionné.
* Modifier un fichier en lecture seule.
* Restaurer un original.
* Traiter une erreur pendant l'écriture.

Tests d'intégrité

Pour chaque format activé :

1. Vérifier le hash de la sauvegarde.
2. Vérifier les coordonnées GPS écrites.
3. Vérifier les métadonnées non ciblées.
4. Vérifier que les pixels décodés sont inchangés.
5. Vérifier la lisibilité du fichier.
6. Vérifier la restauration exacte.

Tests de sécurité

* Traversée de chemin.
* Lien symbolique.
* Fichier remplacé entre lecture et écriture.
* Modification externe concurrente.
* Permission insuffisante.
* Sauvegarde impossible.
* Disque plein.
* Interruption brutale.
* Tentative de désactivation de la sauvegarde.
* Tentative de modification sans confirmation.

Tous ces tests doivent être exécutés et documentés.

Ne pas remplacer les tests réels par de simples mocks.

Les mocks peuvent compléter les tests, mais ne les remplacent pas.

## 9. EXIGENCES DE QUALITÉ ET DE NON-RÉGRESSION

Pendant tout le développement :

* Conserver les fonctionnalités existantes.
* Ne pas réécrire inutilement les modules existants.
* Respecter les conventions du dépôt.
* Éviter les dépendances inutiles.
* Ne pas introduire de service cloud obligatoire.
* Privilégier un fonctionnement local.
* Ne pas modifier les bases de données existantes sans nécessité documentée.
* Maintenir les performances de l'indexation et de la consultation.
* Documenter toute migration nécessaire.
* Prévoir la désactivation propre de WRITE si une dépendance manque.

Avant chaque phase, établir l'état de référence des tests existants.

Après chaque phase, exécuter les tests concernés et les tests de non-régression.

Ne pas masquer les erreurs ni transformer des fonctionnalités non opérationnelles en succès simulés.

## 10. DOCUMENTATION À PRODUIRE

Créer ou mettre à jour les documents suivants :

* `docs/architecture/READ_ONLY_WRITE.md`
* `docs/architecture/WRITE_SERVICE.md`
* `docs/architecture/BACKUP_AND_RESTORE.md`
* `docs/architecture/GPS_GEOTAGGING.md`
* `docs/security/WRITE_SECURITY.md`
* `docs/testing/WRITE_TEST_PLAN.md`
* `docs/testing/WRITE_TEST_RESULTS.md`
* `docs/compatibility/IMAGE_FORMATS.md`

Adapter les chemins si le dépôt possède déjà une convention documentaire différente.

Mettre à jour également :

* README.
* CHANGELOG.
* Documentation utilisateur.
* Documentation d'installation si ExifTool devient une dépendance.

Documenter clairement les formats activés, les formats en attente de validation et les limitations Apple Photos.

## 11. MÉTHODE DE TRAVAIL IMPOSÉE

Travailler par phases.

Ne pas réaliser une réécriture globale.

Ordre obligatoire :

1. Audit sans modification.
2. Proposition d'architecture fondée sur le code réel.
3. Implémentation READ ONLY / WRITE.
4. Tests de sécurité.
5. Gestionnaire de sauvegardes et restauration.
6. Tests d'intégrité.
7. GPS Geotagging individuel.
8. Tests sur des fichiers réels.
9. Compatibilité des formats.
10. Historique et documentation.

À la fin de chaque phase :

* Présenter les fichiers créés ou modifiés.
* Expliquer les décisions techniques.
* Donner les tests exécutés.
* Présenter les résultats réels.
* Lister les problèmes rencontrés.
* Identifier les tâches restantes.

Ne pas passer silencieusement à une phase suivante si une phase critique échoue.

Ne jamais déclarer une fonctionnalité terminée si elle n'a pas été testée.

## 12. RAPPORT FINAL OBLIGATOIRE

À la fin de l'évolution, produire un rapport :

`docs/reports/WRITE_IMPLEMENTATION_FINAL_REPORT.md`

Il doit contenir :

1. Architecture finale.
2. Séparation READ ONLY / WRITE.
3. Fonctionnalités réellement implémentées.
4. Fonctionnalités réellement testées.
5. Formats compatibles et validés.
6. Résultats des tests de sécurité.
7. Résultats des tests d'intégrité.
8. Vérification des sauvegardes et restaurations.
9. Vérification de la préservation des photographies.
10. État de la compatibilité Apple Photos.
11. Liste des limitations.
12. Liste des fonctionnalités restantes.
13. Instructions d'installation et d'utilisation.
14. Éventuelles migrations nécessaires.

Présenter une matrice avec quatre états distincts :

* FONCTIONNEL ET VÉRIFIÉ
* IMPLÉMENTÉ MAIS NON VÉRIFIÉ
* PARTIELLEMENT IMPLÉMENTÉ
* NON IMPLÉMENTÉ

Fournir les preuves de validation : commandes, tests, résultats et exemples de fichiers réellement traités.

## 13. RÉSULTAT ATTENDU

À terme, iPhotor doit disposer d'une architecture dans laquelle :

* READ ONLY reste le mode normal et sûr.
* WRITE est indépendant et explicitement sollicité.
* Seules les photographies sélectionnées peuvent être modifiées.
* Chaque modification est précédée d'une sauvegarde vérifiée.
* Les coordonnées GPS peuvent être ajoutées ou corrigées dans les fichiers originaux.
* Les autres métadonnées et les pixels photographiques sont préservés.
* Chaque opération est vérifiée et historisée.
* Chaque original peut être restauré exactement.
* Les bibliothèques Apple Photos sont protégées.
* Les formats non validés restent en lecture seule.

PRIORITÉ ABSOLUE : la sécurité et l'intégrité des photographies priment sur la rapidité de développement et sur le nombre de formats supportés.

Commence maintenant par la PHASE 0 : audit complet du dépôt, sans aucune modification du code.

Ne commence pas l'implémentation avant d'avoir établi un diagnostic réel de l'architecture actuelle et présenté le plan technique correspondant.
