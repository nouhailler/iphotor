# Étape 1 — module de fabrication vidéo (4.1.0)

Date : 25/12/2026. Cahier des charges : `CAHIER_DES_CHARGES_EXPORT_VIDEO.md` (§ 16, étape 1).
Statut : **écrit et essayé hors interface, non commité**. L'étape attend la validation de l'auteur.

## 1. Ce qui est fait

### `iphotorlib/video.py` (nouveau, sans Tkinter, 870 lignes)

**Réglages**
- `DEFAULTS`, `normalize()` : mode carte ou diaporama, 1080p ou 720p, 25 ou 30 images par seconde.
- Durée par photo de 2 à 8 s, fondu de 0 à 1 s, zoom lent, bandeau, nombre de photos par arrêt, musique.

**Plan** : `make_plan(days, opts, title, place_name)`, à partir des journées de `voyage.build_days`.
- Séquences, dans l'ordre :
  1. le titre ;
  2. la vue d'ensemble ;
  3. pour chaque journée : un intertitre, puis la carte du jour (zoom de toute la journée jusqu'au premier arrêt), puis, pour chaque arrêt, le trajet suivi des photos ;
  4. l'image de fin.
- Les photos sans coordonnées restent dans leur journée, dans l'ordre donné, sans déplacement sur la carte.
- `Plan.duration`, `frames`, `photos` et `long` (plus de 20 minutes) servent au dialogue de l'étape 2.

**Couverture** : `coverage(plan, tile_dir)` donne les tuiles en cache et les tuiles absentes, sans lire aucune image.

**Composition** : `Renderer.frame(t)` compose l'image de n'importe quel instant.
- Fondu enchaîné, zoom lent, photo entière sur un fond uni sombre (Q7).
- Bandeau : date et heure, lieu, légende.
- Vidéos de la photothèque : une image tirée par `ffmpeg`, la vignette si cela échoue, avec un pictogramme ▶ (Q8).
- Photo illisible : un carton « Photo illisible », et la photo figure dans le bilan.
- Cartes : une seule composition par journée, 1,6 fois plus grande que la vidéo. La caméra s'y déplace et le tracé avance.
- Attribution OpenStreetMap sur chaque image de carte qui utilise des tuiles, et sur l'image de fin dans ce cas seulement.
- Police Inter si elle est installée.
- Deux fils de travail préparent les deux séquences suivantes, puis les libèrent après usage.

**Fabrication** : `render_video(plan, dest, …)`.
- Les images passent à `ffmpeg` par un tube : H.264 `yuv420p`, MP4 `+faststart`, musique en AAC répétée si elle est trop courte (Q6), avec un fondu de sortie de 2 s.
- La vidéo est écrite dans `<nom>.mp4.partiel`, puis renommée.
- Arrêt (`cancel`) ou erreur : `ffmpeg` est arrêté et seul le fichier partiel est supprimé.
- `check_dest` (le garde-fou `assert_outside` de l'appelant) est appelé avant toute écriture.
- La progression envoie l'image en cours, le total et un libellé (« Jour 2 — photo 3 / 8 »).
- Une erreur d'`ffmpeg` est rapportée avec ses dernières lignes.

**`ffmpeg`** : `find_ffmpeg()` cherche dans le `PATH`, puis sous Windows dans `Program Files\ffmpeg\bin`. `install_hint()` donne le message d'installation propre à chaque système.

### `iphotorlib/cartefixe.py` (modifié, compatible)

- `render()` reçoit deux paramètres :
  - `route=False` donne le fond seul ;
  - `attribution=False` laisse l'appelant inscrire l'attribution.
- `render()` renvoie aussi `origin`.
- Le cadrage et le parcours des tuiles sont extraits dans `view()` et `_tiles()`. La nouvelle fonction `coverage()` s'en sert, avec le même calcul que `render()`.
- Le comportement pour les carnets et les catalogues est inchangé : `test_carnets` 12/12, `test_catalogues` 17/17.

## 2. Vérifications faites (hors interface, images générées)

Aucune photo réelle n'a servi. Les scripts d'essai sont dans le dossier temporaire de la session ; ils ne sont pas dans le dépôt.

| Essai | Résultat |
|---|---|
| Compilation, `ruff` | OK |
| `test_carnets`, `test_catalogues`, `test_v4`, `test_lib` (cartefixe modifié) | 12, 17, 18 et 25 OK |
| Vidéo 720p, mode carte, avec musique (2 jours, 6 arrêts, 15 éléments : une photo sans GPS, un fichier absent, un clip vidéo) | 44,2 s, 1 105 images, en 9,1 s ; `ffprobe` : H.264 1280 × 720, 1 105 images, AAC de 44,2 s (son de 7 s répété) ; le fichier absent est listé dans `unreadable` |
| Même plan en mode diaporama, sans zoom lent | 31,2 s, 780 images, en 2,3 s ; aucune carte dans les séquences |
| Vidéo 1080p sur une zone dont les tuiles sont en cache | 44 tuiles utilisées, 108 absentes (fond uni) ; attribution présente ; **13,8 ms par image** |
| Arrêt après 40 images | aucun fichier partiel, aucun fichier final |
| `check_dest` qui refuse | `PermissionError` avant toute écriture, aucun fichier créé |

J'ai regardé les images de contrôle : titre, trajet sur une carte avec et sans tuiles, vue d'ensemble, fondu entre un portrait et un paysage, bandeau.

Une correction a suivi cet examen : le repère de l'arrêt en cours, blanc, était invisible sur un fond clair. Il est maintenant cerné de foncé.

## 3. Ce qui n'est pas fait ou pas vérifié

- **Aucune interface** : le dialogue, les entrées depuis la carte et les carnets, la progression et le bilan viennent aux étapes 2 et 3.
- **Pas encore de `tests/test_video.py`** : il est prévu à l'étape 5.
- **Pas d'essai sur de vraies photos** : le décodage de gros JPEG, HEIC ou RAW passera par le chargeur d'iphotor (`load_pil_image`), branché à l'étape 2.
- La vitesse n'a été mesurée que sur des images générées, plus légères que de vraies photos.
- **Non essayé** : Windows, une vidéo de plus de quelques minutes, le 30 images par seconde.

## 4. Points pour la suite

- Étape 2 : le chargeur de photos d'iphotor, `check_dest` = `assert_outside` de chaque source, et `place_name` par `lieux.py`.
- La carte du jour est cadrée sur les arrêts du jour. Avec des arrêts très proches, le zoom monte jusqu'à 16, où le cache a souvent peu de tuiles. Une piste : plafonner le zoom au niveau le plus détaillé dont des tuiles sont en cache. À décider avec l'auteur après essai.
