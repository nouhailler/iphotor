# Matrice finale des fonctionnalités V4 — état réel à la sortie (4.0.0)

Date : 25/12/2026, étape 7. Cette matrice reprend chaque ligne de `MATRICE_FONCTIONNALITES.md` (l'état de départ, en 3.0.0) et donne son état réel, avec la preuve.

**Statuts**
- **T** — terminé et testé : un test automatique réussi le 25/12/2026, cité dans la colonne Preuve.
- **T+A** — testé, et essayé aussi par l'auteur sur un paquet d'essai `3.0.0+v4etapeN`.
- **I** — implémenté, sans test automatique ni essai rapporté.
- **P** — partiel : la limite est indiquée.
- **R** — reporté ou écarté, avec la raison.

Abréviations des suites : `gv4` = `tests/test_gui_v4.py` (interface V4, 42 contrôles) ; `gv2` = `test_gui_v2.py` ; `reg` = `regression_gui.py` ; `ferm` = `fermeture_gui.py`.

## Chantier 1 — Perfectionnement de la V3

| Fonction | Statut | Preuve, limite |
|---|---|---|
| Fenêtres secondaires sur un modèle commun (`StudioWindow`) | T+A | `test_gui_21`, `test_accueil`, `gv2`, `gv4` ; essai de l'auteur (étape 1) ; captures 05, 12, 13, 15, 16 |
| Statistiques : barre de filtres visible, données manquantes distinguées | T+A | `gv2` (statistiques B), `test_design` ; captures 05 avant et après |
| Doublons : comparaison côte à côte, planche-contact, aucune suppression | T+A | `gv2` C2 et C3 ; essai de l'auteur |
| Recherche avancée : présentation, groupes, compte en direct | T | `gv2` B1 à B7, `gv4` A1 |
| Chronologie : ‹ › et « Voir les N photos » | T+A | `test_v4.test_chronologie`, `gv2` |
| Carte HiDPI : tuiles nettes | T+A | `test_v4.test_tuiles` (recomposition par les tuiles du niveau suivant) ; essai de l'auteur à 150 % |
| Cache des tuiles visible et vidable | T+A | `test_v4.test_tuiles` ; Réglages › Carte |
| Performances des grandes photothèques | T | `perf.py`, `perf_gui.py` jusqu'à 100 000 photos (`TESTS_FINAL.md` § 4) |
| Suites d'interface exécutées sous Linux | T | les 7 suites d'interface du 25/12 (`TESTS_FINAL.md` § 2) |
| A19 : aucun message Tk à la fermeture | T | `ferm 3` : 12/12, 4 scénarios × 3 |
| A22 : temps de dessin de la grille | T | `perf_gui.py` : 11 à 15 ms de 10 000 à 100 000 photos |
| A23, A24 : tests réparés | T | `gv2` 67/67 |
| Captures réelles avant / après | T | 156 images, `CAPTURES_AVANT_APRES.md` |
| Thèmes clair et sombre | T | captures des deux thèmes, `test_design` |
| A5 : fabrication Windows | **P** | CI du 25/12 à 17 h 27 (exécution 51821807141, commit `73e88c2`) : exécutable fabriqué et essayé par la CI ; un contrôle d'interface en échec (A36, corrigé) ; CI du 25/12 à 17 h 42 (exécution 51825237036, commit `9f90e1b`) entièrement réussie ; jamais essayé à la main, non joint à la release 4.0.0 |
| A25 : échecs des tests Windows remontés | T | exécutions CI du 24/12 et du 25/12 : les suites en échec sont listées, l'étape échoue |

## Chantier 2 — Nouveaux espaces

### A. Collections intelligentes enrichies

| Fonction | Statut | Preuve, limite |
|---|---|---|
| Combinaison de critères ET / OU | T+A | `test_lib`, `gv2` B |
| Groupes de conditions imbriqués | T+A | `test_v4.test_groupe_ou_dans_et`, `test_groupe_vide_neutre`, `test_profondeur` ; `gv4` A1 (compte exact comparé à une requête SQL directe) |
| Période, date, année, mois, intervalle | T | `test_lib` |
| Appareil, objectif, focale, ouverture, ISO, pose | T | `test_lib`, `test_v4` |
| Flash, programme d'exposition, fabricant d'objectif | T | `test_v4.test_flash_programme_fabricant_objectif`, `test_flash_non_exclut_inconnu` |
| Lieu : pays, région, ville | T+A | `test_v4.test_lieux` ; nécessite les noms de lieux GeoNames (téléchargement facultatif) |
| Zone GPS (rayon) | T | `test_v4.test_zone_gps` |
| Format, dimensions, orientation, favoris, tags, notes, EXIF présent | T | `test_lib` |
| Album ou dossier d'origine | T | `test_lib` (champ `album` et `folder` ; choix par saisie du nom) |
| Nombre de résultats immédiat | T+A | `gv4` A1 |
| Actualisation à l'ouverture | T | `gv4` A3 |
| Modifier, renommer, supprimer, **dupliquer** | T+A | `test_v4.test_duplication`, `gv4` A4 |
| Créer depuis une recherche avancée | T | `gv2`, `gv4` A2 |
| Collections antérieures préservées (migration) | T | `test_v4.test_v2_vers_v3_sans_perte`, `test_ancien_format`, `test_migrate_file_avant_attach` |

### B. Explorateur photographique EXIF

| Fonction | Statut | Preuve, limite |
|---|---|---|
| Appareils : liste, comptes, première et dernière utilisation | T+A | `test_v4.test_repartition_et_evolution` ; `gv4` B2 ; capture 12 |
| Évolution par année | T | `test_v4.test_repartition_et_evolution` ; capture 12 (graphique) |
| Objectifs, focales, ouvertures, ISO, vitesses, flash, programmes | T | `test_v4.test_repartition_et_evolution`, `test_ordre_naturel_et_comparaison` ; `gv4` B1 (9 champs) |
| Absent, inconnu et renseigné distingués (couverture par champ) | T | `test_v4.test_couverture`, `test_exif_incomplets` |
| Clic sur une valeur → photos dans la grille | T+A | `gv4` B3 |
| Comparaison de deux valeurs | T | `gv4` B4, `test_ordre_naturel_et_comparaison` |
| Calcul sans relire les fichiers à l'ouverture | T | `test_v4.test_relecture_progressive` (seule l'analyse relit) |
| Fabricants d'objectifs inconnus des photos anciennes | P | une nouvelle analyse est nécessaire une fois (`ANOMALIES_RESTANTES.md` § 3) |

### C. Carnet de voyages photographique

| Fonction | Statut | Preuve, limite |
|---|---|---|
| Journées, arrêts, distances à vol d'oiseau | T+A | `test_carnets.test_jours_arrets_et_photos_sans_gps` ; `gv4` C3 |
| Voyage persistant (nom, description, textes par journée) | T+A | `test_carnets.test_crud_ordre_et_textes` |
| Création depuis la sélection ou une vue (période, collection, album, pays) | T+A | `gv4` C1 et C2 |
| Création depuis la carte (journées, plage horaire) | T+A | `gv4` D1 à D4 ; demandé et essayé par l'auteur à l'étape 4 |
| Photos sans GPS dans le voyage | T | `test_carnets.test_jours_arrets_et_photos_sans_gps` |
| Éditeur : textes, légendes, ordre, exclusion, contenu du carnet | T+A | `test_carnets.test_crud_ordre_et_textes`, `gv4` C4 |
| Aperçu avant génération | I | bouton *Aperçu* (PDF ou HTML) : pas de contrôle automatique de la fenêtre ouverte |
| Export HTML autonome | T | `test_carnets.test_html_autonome`, `gv4` (0 ressource distante, images présentes) |
| Export ODT et DOCX éditables | T+A | `test_odt_valide`, `test_docx_valide`, `test_relecture_libreoffice_et_pdf` ; `gv4` ; ouverts par l'auteur dans LibreOffice |
| Export PDF (LibreOffice) | T+A | `test_relecture_libreoffice_et_pdf`, `gv4` ; `test_pdf_sans_libreoffice` (message clair) |
| Carte figée dans le document | P | `test_carnets.test_carte_hors_ligne` ; seules les tuiles déjà en cache, aucun téléchargement |
| Copies sans métadonnées, originaux intacts | T | `test_carnets.test_copie_sans_metadonnees_et_original_intact`, `gv4` (lecture seule) |
| Une photo par page, centrée | T+A | demande de l'auteur (étape 4) ; `test_catalogues` |

### D. Générateur de catalogues

| Fonction | Statut | Preuve, limite |
|---|---|---|
| Sources : sélection, vue, voyage | T+A | `gv4` E1 ; sources « collection, album, période, jour, pays » obtenues en affichant la vue |
| Champs au choix (13), jamais inventés | T | `test_catalogues.test_rien_n_est_invente`, `test_technique_non_renseigne` |
| 6 modèles | T+A | `test_catalogues.test_tous_modeles_tous_formats`, `test_changement_de_modele` ; exemples dans `reports/v4/exemples/` |
| Personnalisation : titre, introduction, pied, numérotation, colonnes, orientation, couverture | T | `test_classique_et_couverture`, `test_editorial_et_numerotation`, `test_odt_paysage_et_pied`, `test_docx_paysage_et_pied`, `test_html_paysage` |
| Réordonner, exclure, légendes propres | T+A | `test_catalogues.test_ordre_exclusion_legendes`, `gv4` E2 et E3 |
| Aperçu fidèle au document final | P | l'aperçu est le PDF final lui-même ; un DOCX relu par LibreOffice peut compter une page de plus (`test_relecture_docx_par_libreoffice`) |
| Exports HTML, ODT, DOCX, PDF hors ligne | T+A | `test_catalogues.test_formats`, `gv4` |
| Photo introuvable signalée, sans bloquer | T | `test_catalogues.test_photo_introuvable_signalee` |
| Informations mises à jour après une nouvelle analyse | P | copiées à l'ajout ; il faut retirer puis rajouter les photos |

### E. Recherche visuelle locale

| Fonction | Statut | Preuve, limite |
|---|---|---|
| Facultative (désactivée par défaut) | T | `gv4` F (activation explicite) |
| Images identiques ou quasi identiques | T | `test_visuel.test_pertinence_signature` |
| Scène ou composition semblable : empreinte intégrée | **P** | pertinente sur le jeu généré (98,9 % même famille dans les 5 premiers), mais **« très très approximative »** sur la vraie photothèque de l'auteur (83 000 photos) |
| Scène ou composition semblable : DINOv2 facultatif | T (jeu) / P (réel) | `test_visuel.test_pertinence_dinov2` sur le jeu généré ; pertinence réelle non mesurée, en cours d'essai chez l'auteur |
| DINOv2 sur l'onnxruntime de Debian | T | variante uint8 automatique, `test_variante_compatible` ; `test_visuel` 13/13 avec Pillow 11.1, numpy 2.2.4 et onnxruntime 1.21 |
| Index séparé, progressif, interrompu puis repris | T+A | `test_visuel.test_interruption_reprise_et_changements`, `gv4` F1 |
| Recherche depuis une photo | T+A | `gv4` F2 |
| Recherche depuis une image du disque | T | `test_visuel.test_image_externe_sans_index` |
| Supprimer l'index seul | T | `test_visuel.test_suppression_de_l_index_seul`, `gv4` F3 |
| Aucun envoi réseau | T | `test_visuel.test_aucun_appel_reseau` ; parcours sous `unshare -rn` (étape 5) |
| Modèle téléchargé vérifié (SHA-256) | T | `test_visuel.test_telechargement_verifie` |
| Recherche par mots (« plage », « chat ») | R | modèle texte-image (CLIP) écarté par la décision sur les dépendances |
| Recherche visuelle dans l'archive Windows | R | ni numpy ni onnxruntime embarqués : seule l'empreinte intégrée y sera disponible |

## Chantier 3 — Licence

| Fonction | Statut | Preuve, limite |
|---|---|---|
| `LICENSE` : texte MIT officiel | T | comparé le 25/12 au texte MIT d'un paquet Debian (`/usr/lib/python3/dist-packages/types_aiofiles-24.1.dist-info/LICENSE`) : identique mot pour mot |
| Titulaire des droits | T | `Copyright (c) 2026 contact@swinux.ch`, tel que demandé par l'auteur le 24/12 |
| Badge et section Licence du README | T | README § 14 |
| Licences des dépendances, modèles et données tiers | T | `DEPENDANCES_ET_LICENCES.md`, README § 14, `copyright` du paquet Debian (DEP-5 vérifié), `LICENCES-TIERS.txt` de l'archive Windows |

## Organisation de l'interface (§ 6 du cahier des charges)

| Fonction | Statut | Preuve |
|---|---|---|
| Groupe PUBLICATION et lanceurs EXIF, Recherche visuelle, Carnets, Catalogues | T+A | `gv4` contrôle 0 (lanceurs dans le bon groupe, reliés au bon espace) ; captures 01 |
