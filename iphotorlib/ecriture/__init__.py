"""V5 — mode WRITE : seul paquet d'iphotor autorisé à modifier un fichier photographique.

Tout le reste d'iphotor reste en lecture seule (CONTEXT.md, § 2). Ce paquet, sans Tkinter, refait
lui-même tous ses contrôles : l'interface lui transmet une demande, jamais une autorisation.

Périmètre de la V5 (décisions de l'auteur du 29/12/2026, docs/audit/WRITE_IMPLEMENTATION_PLAN.md) :
coordonnées GPS des JPEG du mode dossier, une photo à la fois, Linux seulement ; bibliothèques
iPhoto / Photos jamais touchées.

Étape 1 : inspection, conversion GPS, ExifTool en lecture, journal.
Étape 2 : sauvegardes vérifiées (``sauvegarde``) et restauration de l'original. La restauration est la
seule opération qui remplace une photo, et seulement par sa copie exacte.
Étape 3 : écriture des coordonnées GPS (``service.write_gps_metadata``), toujours dans un temporaire
écrit par ExifTool, vérifié (``verification``), puis substitué à l'original par ``os.replace``.
"""
