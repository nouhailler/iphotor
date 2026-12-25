# Cahier des charges — export vidéo d'un itinéraire (proposition pour la 4.1.0)

Date : 25/12/2026. **Statut : validé par l'auteur le 25/12/2026** (« Oui, toutes » : toutes les propositions du § 15 sont retenues). Aucun code n'est écrit.

Les points marqués **À décider** dans le texte sont tranchés au § 15 : la proposition par défaut a été retenue partout. Le développement commence après la publication de la 4.0.0 (Q10).

---

## 1. Objectif

Depuis un itinéraire, fabriquer une **vidéo MP4** qui raconte le voyage :

- la carte, avec un tracé qui avance d'un arrêt à l'autre ;
- les photos de chaque arrêt, en diaporama, avec la date, l'heure et le lieu.

La vidéo est un **nouveau fichier**, enregistré à l'endroit choisi par l'utilisateur. On peut la regarder sur un téléviseur, un téléphone ou un ordinateur, et la partager.

iphotor reste un explorateur et un outil de valorisation : ce n'est pas un logiciel de montage. Aucune édition image par image, aucune piste multiple, aucun effet hors de ceux du § 5.

## 2. Règles absolues (reprises de la V4)

1. **Lecture seule.** Aucune écriture dans :
   - les bibliothèques iPhoto et Photos, ni leurs bases SQLite ;
   - les dossiers explorés ;
   - les originaux, leurs métadonnées et les fichiers annexes des photothèques.

   Le fichier vidéo est refusé par `assert_outside()` s'il tombe dans une source consultée, comme tout export existant.
2. **Aucune dépendance Internet nouvelle.** La carte est faite des tuiles **déjà dans le cache** d'iphotor, comme pour les carnets (`cartefixe.py`). Une zone jamais affichée apparaît en fond uni, et le bilan final le signale.
3. **Tout en local.** Aucun compte, aucun serveur, aucune photo envoyée à un service extérieur.
4. **Aucune suppression de photo.** Seul un fichier vidéo **inachevé**, créé par iphotor lui-même, est retiré après une annulation ou une erreur (§ 9).
5. **Pas de nouveau design system.** Le dialogue reprend `TaskDialog` / `_Dialog`, les styles et les icônes existants.
6. **Attribution OpenStreetMap.** « © les contributeurs d'OpenStreetMap » est inscrite sur chaque image de carte qui utilise des tuiles, puis sur l'image de fin (licence ODbL).
7. **Aucune annonce sans preuve.** Une fonction n'est dite terminée qu'avec des tests et une vidéo réelle vérifiée.

## 3. Ce qui existe déjà et sera réutilisé

| Besoin | Existant | Fichier |
|---|---|---|
| Journées, arrêts, distances d'un voyage | `build_days`, `stops_of`, `summary`, `period_label`, `km_label` | `iphotorlib/voyage.py` |
| Carte figée hors ligne, tracé par journée en couleurs | `cartefixe.render` (tuiles en cache seulement, `missing` signalé), `DAY_COLORS` | `iphotorlib/cartefixe.py` |
| Projection et tuiles | `to_world`, `fit_zoom`, `TILE_SIZE` | `iphotorlib/tiles.py` |
| Lecture de l'itinéraire (ordre des arrêts, date, lieu) | `toggle_play`, `_play_step` (2.14) | `iphotor.py`, fenêtre de la carte |
| Noms de lieux hors ligne (GeoNames) | ville, région, pays d'une position | `iphotorlib/lieux.py` |
| Ouverture d'une image (orientation EXIF, HEIC, RAW avec aperçu) | `load_pil_image`, `find_display_file` | `iphotor.py` |
| Carnets de voyage : titre, textes par journée, légendes, ordre choisi | projets | `iphotorlib/projets.py` |
| Export en arrière-plan avec progression | `export_voyage`, moteur de documents | `iphotor.py`, `iphotorlib/documents/` |
| Programme externe facultatif cherché sur le disque | `find_soffice` (LibreOffice) | `iphotorlib/documents/pdf.py` |
| Garde-fou d'écriture | `assert_outside`, `osutil.is_inside` | `iphotor.py`, `iphotorlib/osutil.py` |

**Nouveau :**
- un module sans Tkinter, `iphotorlib/video.py`, qui compose les images et pilote `ffmpeg` ;
- le dialogue « Créer la vidéo » dans `iphotor.py`.

## 4. Points d'entrée

**À décider — proposition : les deux.**

1. **Carte, itinéraire affiché.** Un bouton « Créer la vidéo… » à côté de « Créer le carnet… », dans la barre de l'itinéraire. La vidéo reprend ce qui est affiché :
   - les journées montrées, ou une seule journée ;
   - la plage horaire ;
   - les arrêts.
2. **Carnet de voyage.** Une commande « Exporter en vidéo… » à côté des exports ODT, PDF, Word et HTML. La vidéo reprend :
   - l'ordre des photos choisi dans le carnet ;
   - le titre et les textes des journées ;
   - les légendes ;
   - les photos écartées, qui restent absentes.

Les deux entrées utilisent le même moteur et le même dialogue.

## 5. Contenu de la vidéo

Les séquences, dans l'ordre :

1. **Titre** (4 s) :
   - le nom de l'itinéraire ou du carnet ;
   - la période (`period_label`), le nombre de jours, de photos et de kilomètres ;
   - une photo du voyage en fond assombri.
2. **Vue d'ensemble** (5 s) : la carte de tout le voyage, avec le tracé de chaque journée dessiné progressivement dans sa couleur.
3. **Pour chaque journée :**
   1. **Intertitre** (2,5 s) : « Jour 3 — mardi 14 juin 2011 », avec les villes traversées (`towns`) et la distance du jour.
   2. **Carte du jour** : le tracé du jour avance d'arrêt en arrêt. Un repère marque l'arrêt en cours, comme le cercle de `_draw_play`.
   3. **Photos de l'arrêt** : le diaporama des photos de cet arrêt, puis retour à la carte pour l'arrêt suivant.
4. **Image de fin** (3 s) : « Réalisé avec iphotor », et l'attribution OpenStreetMap si des tuiles ont servi.

**Sur chaque photo**, un bandeau discret en bas indique :
- la date et l'heure ;
- le lieu, si les noms de lieux sont installés (sinon rien, et jamais de coordonnées brutes par défaut) ;
- la légende du carnet, s'il y en a une.

**Effets** (aucun autre) :
- un fondu enchaîné entre deux images, réglable de 0 à 1 s, 0,6 s par défaut ;
- un **zoom lent** facultatif sur chaque photo (effet « Ken Burns »), au plus 8 %, centré ;
- pour une photo en portrait ou un panorama, la photo entière sur un fond uni sombre. **À décider** : fond uni ou fond flou de la même photo.

**Variante.** Un mode « **Diaporama seul** » : titre, intertitres et photos, sans aucune carte. Il convient aussi aux photos non géolocalisées. **À décider** : faut-il le proposer ?

**Photos sans coordonnées** dans un itinéraire venu d'un carnet : elles sont placées à leur rang chronologique dans la journée, sans déplacement sur la carte.

## 6. Dialogue « Créer la vidéo »

Le dialogue reprend les fenêtres V4 (`TaskDialog`). Les réglages sont mémorisés dans les préférences.

| Réglage | Valeurs | Par défaut |
|---|---|---|
| Contenu | Carte et photos / Diaporama seul | Carte et photos |
| Taille | 1920 × 1080 (1080p) / 1280 × 720 (720p) | 1080p — **À décider** |
| Images par seconde | 25 / 30 | 25 |
| Durée par photo | 2 à 8 s | 3 s — **À décider** |
| Fondu | 0 à 1 s | 0,6 s |
| Zoom lent sur les photos | oui / non | oui |
| Bandeau (date, lieu, légende) | oui / non | oui |
| Photos par arrêt | toutes / au plus N | toutes |
| Musique | aucune / un fichier audio choisi | aucune — **À décider** |
| Fichier de sortie | dialogue « Enregistrer sous », extension `.mp4` | `<nom de l'itinéraire>.mp4` |

**Avant la fabrication**, le dialogue affiche :
- la **durée estimée** de la vidéo et le nombre de photos ;
- les **tuiles absentes** : « 12 tuiles de carte ne sont pas en cache : ces zones apparaîtront en fond uni. Affichez-les une fois dans la carte pour les inclure. »

Au-delà de 20 minutes de vidéo, il demande une confirmation et propose de limiter le nombre de photos par arrêt.

## 7. Fabrication

**Composition des images**
- Pillow compose chaque image en mémoire, dans le module sans Tkinter.
- **Carte** : une grande image figée par journée, composée **une seule fois** avec `cartefixe.render`, à une taille supérieure à celle de la vidéo. Le mouvement vient du recadrage progressif de cette image et du tracé dessiné jusqu'au point courant.
  - Pas de changement de niveau de zoom des tuiles pendant l'animation : moins d'images à lire, et seulement les tuiles du cache.
  - Le cadrage suit l'arrêt en cours quand il sort de la zone centrale, comme `_play_step`.
- **Photos** : chaque photo est ouverte **une fois**, en lecture seule, avec `load_pil_image`, puis réduite à environ 1,1 fois la taille de la vidéo pour le zoom lent.
  - Une photo illisible est remplacée par un carton « Photo illisible ». La vidéo continue, et le bilan la liste.
- **Vidéos de la photothèque** : représentées par une image fixe, avec un pictogramme ▶. **À décider** : la vignette déjà conservée par iphotor, ou une image tirée de la vidéo par `ffmpeg` (lecture seule).
- **Textes** : la police Inter si elle est installée (`fonts-inter`, déjà recommandée), sinon la police par défaut de Pillow. `cartefixe` n'utilise aujourd'hui que cette dernière.

**Encodage**
- Les images sont envoyées à `ffmpeg` par un tube, sans fichier intermédiaire :

  ```
  ffmpeg -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 25 -i - [-i musique] \
         -c:v libx264 -pix_fmt yuv420p -crf 20 -preset medium [-c:a aac -shortest -af afade…] \
         -movflags +faststart <fichier>.mp4.partiel
  ```

- Le format H.264 / AAC en MP4 se lit partout. Le paquet `ffmpeg` de Debian 13 (7.1.6) fournit `libx264` et `aac` ; c'est vérifié sur la machine de développement.
- **Musique**, si elle est retenue :
  - le fichier choisi est seulement lu ;
  - il est coupé à la fin de la vidéo, avec un fondu de sortie de 2 s ;
  - s'il est trop court, il est répété ou suivi de silence (**À décider**).

  L'utilisateur reste responsable des droits sur la musique ; le dialogue le rappelle en une ligne.

## 8. Dépendances et plates-formes

| Plate-forme | `ffmpeg` | Comportement |
|---|---|---|
| Debian | paquet `ffmpeg`, ajouté en `Suggests` du paquet iphotor | Sans lui, la commande reste visible mais explique : « Installez le paquet ffmpeg (sudo apt install ffmpeg) ». |
| Windows | **non embarqué** dans l'archive (taille, licence) | Cherché dans le `PATH`, puis dans `Program Files`. Sans lui, même message, avec le lien du site officiel d'ffmpeg (texte seulement, aucun téléchargement par iphotor). |

Remarque : LibreOffice, qui sert au PDF, n'est pas déclaré non plus dans le paquet Debian (`packaging/build-deb.sh`). On pourrait l'ajouter en `Suggests` en même temps. **À décider.**

Aucune bibliothèque Python nouvelle : Pillow et `subprocess` suffisent.

## 9. Arrière-plan, progression, arrêt

- La fabrication tourne dans un fil d'exécution séparé. L'interface reste utilisable.
- La progression affiche l'image en cours sur le total, la séquence (« Jour 3 — arrêt 5 / 12 ») et le temps restant estimé.
- Un bouton **Arrêter** est disponible. Après un arrêt ou une erreur, le fichier `.mp4.partiel` créé par iphotor est supprimé ; aucun autre fichier n'est touché.
- En cas de réussite, `.mp4.partiel` est renommé en `.mp4`. Un fichier existant n'est remplacé qu'après confirmation dans « Enregistrer sous ».
- **Bilan final** :
  - durée, taille du fichier, nombre de photos ;
  - photos illisibles et tuiles absentes ;
  - boutons « Ouvrir la vidéo » (lecteur du système, `xdg-open`) et « Ouvrir le dossier ».
- Une erreur d'`ffmpeg` est affichée avec ses dernières lignes, en clair.
- Fermer iphotor pendant une fabrication demande une confirmation, puis arrête proprement `ffmpeg` et retire le fichier partiel. C'est nouveau : `MainWindow.quit` ne demande rien aujourd'hui, même pendant l'indexation visuelle.

## 10. Performances (objectifs, à mesurer)

- Composition d'une image en 1080p : 40 ms au plus en moyenne.
- Une vidéo de 3 minutes en 1080p, 25 images par seconde (4 500 images), fabriquée en moins de **4 minutes** sur la machine de développement.
- Mémoire : moins de 500 Mo en plus de l'application. On ne garde en mémoire que la photo courante, la suivante et les cartes du jour.

## 11. Hors périmètre de la 4.1.0

- Les extraits des vidéos de la photothèque, joués dans la vidéo.
- Le montage à la main : ordre libre hors carnet, durée photo par photo, textes animés.
- Le téléchargement de tuiles manquantes au moment de l'export.
- La voix off, les sous-titres en fichier séparé, les formats autres que MP4 (WebM, GIF animé).
- La publication directe sur un service en ligne.

## 12. Documentation

- `README.md` : une ligne dans les fonctions, avec la dépendance facultative `ffmpeg`.
- `docs/guide-fonctionnalites.md` : une section « Exporter un itinéraire en vidéo ».
- `CHANGELOG.md` : la section 4.1.0.
- `CONTEXT.md` : l'état du travail.
- `reports/v4.1/` : la matrice et les tests, avec une **vidéo d'exemple réelle** faite sur la photothèque de démonstration (jamais sur des photos privées de l'auteur).

## 13. Tests (à la fin du développement, selon la règle de l'auteur)

**Sans interface**, dans un nouveau `tests/test_video.py` :
- séquencement (titre, journées, arrêts, durées) et durée estimée = durée réelle ;
- composition d'une image : taille, bandeau, attribution présente dès qu'une tuile est utilisée ;
- fichier MP4 valide, lu par `ffprobe` : codec, taille, durée, nombre d'images ;
- arrêt en cours : plus de fichier `.partiel`, aucun autre fichier touché ;
- refus d'écrire dans une source (`assert_outside`) ;
- absence d'`ffmpeg` : message clair, aucune exception ;
- **lecture seule** : `snapshot()` / `diff()` des sources avant et après.

**Interface**, ajoutée à `test_gui_v4.py` ou dans une suite à part :
- ouverture du dialogue depuis la carte et depuis un carnet ;
- fabrication courte (720p, 1 s par photo) ;
- bilan affiché.

**Essai réel** : une vidéo de démonstration regardée en entier, avec des images extraites pour le rapport.

## 14. Critères d'acceptation

1. Depuis la carte **et** depuis un carnet (si les deux sont retenus), une vidéo MP4 lisible par un lecteur standard est produite.
2. Elle suit l'ordre de l'itinéraire, ou celui du carnet, et respecte les journées, la plage horaire et les photos écartées.
3. Aucun fichier source n'est modifié (contrôle `snapshot()`), et aucune connexion réseau n'a lieu pendant l'export.
4. L'attribution OpenStreetMap figure dès qu'une tuile est utilisée.
5. L'arrêt en cours ne laisse aucun fichier partiel.
6. Sans `ffmpeg`, le message est clair et l'application ne plante pas.
7. Les objectifs du § 10 sont tenus, ou leur écart est mesuré et expliqué.
8. Les thèmes clair et sombre et le HiDPI sont respectés dans le dialogue.
9. Toutes les suites existantes réussissent toujours.

## 15. Questions à trancher

| # | Question | Décision (25/12/2026) |
|---|---|---|
| Q1 | Points d'entrée : la carte, un carnet, ou les deux ? | les deux |
| Q2 | Proposer aussi le mode « Diaporama seul » (sans carte) ? | oui |
| Q3 | Taille par défaut : 1080p ou 720p ? | 1080p, 720p au choix |
| Q4 | Durée par photo par défaut ? | 3 s, réglable de 2 à 8 s |
| Q5 | Musique : possible (un fichier choisi) ou pas de son ? | possible, aucune par défaut |
| Q6 | Musique trop courte : la répéter, ou silence ensuite ? | la répéter |
| Q7 | Fond des photos en portrait : uni sombre ou flou de la photo ? | uni sombre |
| Q8 | Vidéos de la photothèque : vignette conservée ou image tirée par `ffmpeg` ? | image tirée par `ffmpeg`, la vignette si cela échoue |
| Q9 | Ajouter `ffmpeg` (et LibreOffice) en `Suggests` du paquet Debian ? | oui, les deux |
| Q10 | Version : publier la 4.0.0 d'abord, puis la vidéo en 4.1.0 ? | oui |

## 16. Étapes proposées

Chaque étape attend la validation de l'auteur. Les tests sont faits à la fin, sauf demande contraire.

| Étape | Contenu |
|---|---|
| 1 | Module `iphotorlib/video.py` : séquencement, composition des images, pilotage d'`ffmpeg`, arrêt, fichier partiel |
| 2 | Dialogue « Créer la vidéo » ; entrée depuis la carte ; progression et bilan |
| 3 | Entrée depuis les carnets ; textes et légendes ; mode « Diaporama seul » ; musique |
| 4 | Paquet Debian (`Suggests`), recherche d'`ffmpeg` sous Windows, documentation |
| 5 | Tests (§ 13), mesures (§ 10), vidéo d'exemple réelle, rapport ; version 4.1.0 |
