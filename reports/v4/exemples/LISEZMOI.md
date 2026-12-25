# Exemples de documents exportés par iphotor 4.0.0

Ces documents ont été réellement produits par le moteur de documents d'iphotor, le 25/12/2026, à partir
d'**images générées** (aucune photo réelle) :

- `python3 tests/demo_carnets.py <dossier>` pour le carnet ;
- `python3 tests/demo_catalogues.py <dossier>` pour les catalogues.

| Dossier | Contenu |
|---|---|
| `carnet/` | carnet « Savoie, juillet 2010 » : 3 journées, 8 photos (1 écartée), textes et légendes. `voyage1.pdf` (4 pages A4), `voyage1.odt`, `voyage1.docx`, `html/` (ouvrir `html/index.html`) |
| `catalogue/` | catalogue « Classique » en 4 formats (`classique.*`, `html-classique/`), plus deux autres modèles en PDF : `technique.pdf` (fiches techniques, 10 pages) et `paysage.pdf` (classique, orientation paysage, une photo écartée) |

- Les cartes des carnets n'ont pas de fond : elles n'utilisent que les tuiles OpenStreetMap déjà présentes dans le cache d'iphotor, vide sur la machine de démonstration.
- Les pages HTML ne contiennent aucune adresse `http` : elles s'ouvrent hors ligne.
- Les photos copiées dans les documents sont réduites et ne gardent aucune métadonnée.
- Les originaux ne sont jamais modifiés.
- Les quatre autres modèles de catalogue (Éditorial, Chronologique, Géographique, Voyage) se régénèrent avec `tests/demo_catalogues.py`.
