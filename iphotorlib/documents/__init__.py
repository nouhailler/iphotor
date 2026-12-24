"""Documents (V4) : un modèle commun (modele.py) et un écrivain par format.

- html.py : page HTML autonome (dossier avec les images copiées, aucune ressource distante) ;
- odt.py  : OpenDocument texte, écrit avec la bibliothèque standard (zip + XML) ;
- docx.py : Office Open XML, écrit avec la bibliothèque standard (zip + XML) ;
- pdf.py  : PDF obtenu en convertissant l'ODT avec LibreOffice, s'il est installé (aucune dépendance
  Python ajoutée) ;
- images.py : copies réduites des photos pour les documents (originaux ouverts en lecture seule) ;
- carnet.py : document d'un carnet de voyage.

Aucun écrivain n'écrit ailleurs que dans le fichier ou le dossier de destination choisi par
l'utilisateur ; la destination est contrôlée par l'appelant (export.check_destination).
"""

from .modele import Block, Document, Image, Section  # noqa: F401

FORMATS = (("html", "Page web (HTML)", ".html"), ("odt", "OpenDocument (ODT)", ".odt"),
           ("docx", "Word (DOCX)", ".docx"), ("pdf", "PDF", ".pdf"))
