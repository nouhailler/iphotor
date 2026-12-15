# Parcours du tutoriel, exécuté par capturer.py (mêmes noms en portée). Un bloc par chapitre du plan.
def btn(texte):
    return bouton(root, texte)


def union(*zones):
    rs = [rect(z) if not isinstance(z, list) else z for z in zones]
    x0, y0 = min(r[0] for r in rs), min(r[1] for r in rs)
    return [x0, y0, max(r[0] + r[2] for r in rs) - x0, max(r[1] + r[3] for r in rs) - y0]


def visible(r):
    """Limite une zone à la partie affichée de la grille."""
    _x, y, _w, hh = rect(app.canvas)
    return [r[0], r[1], r[2], min(r[1] + r[3], y + hh - 4) - r[1]]


def etiquette(win, texte):
    return next(w for w in h.walk(win) if w.winfo_class() in ("TLabel", "TRadiobutton", "TCheckbutton")
                and w.winfo_viewable() and str(w.cget("text")).strip().startswith(texte))


def modal(prefixe, action):
    """Comme h.on_modal, mais une erreur arrête la capture au lieu d'être ignorée."""
    def go(w):
        try:
            action(w)
        except Exception as exc:
            h.errors.append(f"{prefixe} : {exc!r}")
            w.destroy()
            raise
    h.on_modal(prefixe, go, delay=100)


# ── 1. Découvrir iphotor ────────────────────────────────────────────────────────────────
app.show_home()
h.wait(2)
ecran("accueil", accueil_promesse=([126, 272, 526, 170], None), accueil_points=([126, 448, 410, 78], None),
      accueil_ouvrir=(btn("Ouvrir une photothèque"), None), accueil_dossier=(btn("Explorer un dossier"), None),
      accueil_explorer=(btn("Explorer mes photos"), "biblio"))

# ── 2. Parcourir sa photothèque ─────────────────────────────────────────────────────────
app.leave_home()
h.wait(0.5)
next(w for w in h.walk(root) if w.winfo_class() == "Panedwindow").sash_place(0, 262, 1)   # panneau un peu moins large
app.tree.selection_set("all")
h.wait(3)
ecran("biblio", biblio_panneau=(union(ligne(app.tree, "all"), ligne(app.tree, "sec:albums"), ligne(app.tree, "missing") if app.tree.exists("missing") else ligne(app.tree, "sec:albums")), None),
      biblio_barre=(union(btn("Recherche avancée"), btn("Infos Apple")), None),
      biblio_albums=(ligne(app.tree, "sec:albums"), "albums"))
app.tree.item("sec:albums", open=True)
for i in app.tree.get_children("sec:albums"):
    app.tree.item(i, open=True)
h.wait(0.5)
print([(i, app.tree.item(i, "text")) for i in app.tree.get_children("sec:albums")])
ecran("albums", albums_bord=(ligne(app.tree, "a:12:flat"), "littoral"))
app.tree.selection_set("a:12:flat")
h.wait(2.5)
ecran("littoral", littoral_trier=(app.lib_sort_box, "tri"))
app.lib_sort_box.focus_force()
root.tk.call("ttk::combobox::Post", app.lib_sort_box)
h.wait(0.5)
x, y, lw, lh = rect(app.lib_sort_box)
ecran("tri", tri_note=([x, y + lh + 37, lw, 18], "trie"))
root.tk.call("ttk::combobox::Unpost", app.lib_sort_box)
app.lib_sort_var.set("Note (meilleures d'abord)")
app._on_lib_sort()
h.wait(2)
ecran("trie", trie_taille=(app.thumb_scale, "grand-1"))
for n, px in enumerate((190, 220, 250), 1):
    app.thumb_scale.set(px)
    h.wait(1.5)
    ecran(f"grand-{n}", 350 if n < 3 else 0, **({"grand_photo": (tuile(0), "photo-1")} if n == 3 else {}))

# ── 3. Regarder une photo ───────────────────────────────────────────────────────────────
app.open_viewer(0)
v = app.viewer
placer(v.win, 140, 1180, 690)
h.wait(1)
ecran("photo-1", photo_suivante=(v.btn_next, "photo-2"), photo_legende=(union(v.info_title, v.info_details), None))
v.next()
h.wait(1)
ecran("photo-2", photo_favori=(v.btn_fav, "photo-fav"))
v._act("fav")
h.wait(0.5)
ecran("photo-fav", photo_zoom=([v.canvas.winfo_rootx() + 270, v.canvas.winfo_rooty() + 10, 600, v.canvas.winfo_height() - 20], "zoom-1"))
for n in range(1, 7):
    v.zoom_by(1.18, 560, 240)
    h.wait(0.5)
    ecran(f"zoom-{n}", 130 if n < 6 else 0, **({"photo_infos": (v.action_buttons["exif"], "infos")} if n == 6 else {}))
v._act("exif")
h.wait(0.5)
d = fenetres()[-1] if fenetres()[-1] is not v.win else fenetres()[0]
placer(d)
h.wait(0.5)
ecran("infos", infos_resume=([rect(d)[0] + 14, rect(d)[1] + 95, rect(d)[2] - 34, 233], None), infos_fermer=(bouton(d, "Fermer"), "photo-fin"))
d.destroy()
h.wait(0.3)
ecran("photo-fin", photo_fermer=(fermer(v.win), "retour"))
v.close()
app.set_thumb_size(160)
app.thumb_scale.set(160)
app.lib_sort_var.set("Ordre de la vue")
app._on_lib_sort()
h.wait(2)
ecran("retour", retour_chronologie=(btn("Chronologie"), "annees"))

# ── 4. Remonter le temps ────────────────────────────────────────────────────────────────
btn("Chronologie").invoke()
h.wait(2.5)
i = next(i for i, p in enumerate(app.periods) if p.year == 2011)
ecran("annees", annees_toutes=(union(tuile(0), tuile(len(app.periods) - 1)), None), annees_2011=(tuile(i), "mois"))
app.open_period(app.periods[i])
h.wait(2)
ecran("mois", mois_tous=(visible(union(tuile(0), tuile(app._columns() - 1), tuile(11))), None), mois_aout=(tuile(7), "jours"))
app.open_period(app.periods[7])
h.wait(2)
ecran("jours", jours_premier=(tuile(0), "jour"))
app.open_period(app.periods[0])
h.wait(2)
ecran("jour", jour_retour=(app.btn_back, None), jour_tout=(ligne(app.tree, "all"), "recherche"))

# ── 5. Rechercher ───────────────────────────────────────────────────────────────────────
app.tree.selection_set("all")
h.wait(2)
app.search_entry.focus_force()
saisie("recherche", "phare", app.search_var.set, app.search_box, "recherche-champ")
ajouter_zone("recherche", "recherche-lancer", app.btn_search, "trouve")
app.do_search()
h.wait(2)
ecran("trouve", trouve_avancee=(btn("Recherche avancée"), "avancee"))
print("phare :", app.total)
btn("Recherche avancée").invoke()
d = app._adv_dialog
placer(d.win, 170, 1000, 480)
ecran("avancee", avancee_ajouter=(bouton(d.win, "Ajouter un critère"), "criteres"))
d.load({"match": "all", "rules": [{"field": "date", "op": "between", "value": "2009-01-01", "value2": "2011-12-31"},
                                  {"field": "rating", "op": "ge", "value": "3"}]})
h.wait(0.5)
ecran("criteres", criteres_liste=(union(d.rows[0]["frame"], d.rows[1]["frame"]), None),
      criteres_et_ou=(union(etiquette(d.win, "tous les"), etiquette(d.win, "au moins")), None),
      criteres_lancer=(bouton(d.win, "Rechercher"), "resultats"))
d.apply()
h.wait(2)
ecran("resultats", resultats_enregistrer=(bouton(d.win, "Enregistrer…"), "nom-recherche"))
print("avancée :", app.total)


def nommer(w):
    placer(w, 300)
    e = h.entries(w)[0]
    e.focus_force()

    def poser(t):
        e.delete(0, "end")
        e.insert(0, t)
    saisie("nom-recherche", "Mieux notées", poser, e, "nom-recherche-champ")
    ajouter_zone("nom-recherche", "nom-recherche-ok", bouton(w, "Enregistrer"), "enregistree")
    bouton(w, "Enregistrer").invoke()


modal("Enregistrer la recherche", nommer)
d.save_search()
d.win.destroy()
h.wait(1)
sid = app.collections.searches()[0][0]
app.tree.see(f"saved:{sid}")
h.wait(0.5)
ecran("enregistree", enregistree_panneau=([32, ligne(app.tree, f"saved:{sid}")[1], 225, 30], None), enregistree_tout=(ligne(app.tree, "all"), "choix-0"))

# ── 6. Organiser sans rien déplacer ─────────────────────────────────────────────────────
app.clear_search()
app.tree.selection_set("all")
h.wait(2.5)
ecran("choix-0", choix_photo=(tuile(0), "choix-1"))
for n, t in enumerate((0, 1, 3, 5), 1):
    h.click_tile(t, state=0x4)
    h.wait(0.4)
    if n < 4:
        ecran(f"choix-{n}", 450)
sel = [w for w in h.walk(app.selbar) if w.winfo_class() == "TButton" and w.winfo_viewable()]
ecran("choix-4", choix_barre=(union(app.selbar_count, sel[-2]), None), choix_tag=(bouton(app.selbar, "Tag"), "tags"))


def poser_tags(w):
    placer(w, 300)
    e = h.entries(w)[0]
    e.focus_force()

    def poser(t):
        e.delete(0, "end")
        e.insert(0, t)
    saisie("tags", "montagne", poser, e, "tags-champ")
    ajouter_zone("tags", "tags-ok", bouton(w, "Ajouter"), "etiquetees")
    bouton(w, "Ajouter").invoke()


modal("Ajouter des tags", poser_tags)
app.batch_add_tags()
h.wait(1)
ecran("etiquetees", etiquetees_album=(bouton(app.selbar, "Album virtuel"), "album"))


def creer_album(w):
    placer(w, 280)
    e = h.entries(w)[0]
    e.focus_force()

    def poser(t):
        e.delete(0, "end")
        e.insert(0, t)
    saisie("album", "Mes sommets", poser, e, "album-champ")
    ajouter_zone("album", "album-ok", bouton(w, "Ajouter"), "album-cree")
    bouton(w, "Ajouter").invoke()


modal("Ajouter à un album virtuel", creer_album)
app.add_to_virtual_album()
h.wait(1)
ecran("album-cree", album_collections=(btn("Collections"), "collections"))
app.mode_var.set(ip.MODE_COLLECTIONS)
app.set_mode(ip.MODE_COLLECTIONS)
aid = app.collections.albums("manual")[0].id
h.wait(1)
app.ctree.selection_set(f"va:{aid}")
h.wait(2.5)
ecran("collections", collections_album=(ligne(app.ctree, f"va:{aid}"), None), collections_photos=(union(tuile(0), tuile(3)), None),
      collections_retour=(btn("Bibliothèque"), "analyse-0"))

# ── 7. Analyser sa collection ───────────────────────────────────────────────────────────
app.mode_var.set(ip.MODE_LIBRARY)
app.set_mode(ip.MODE_LIBRARY)
app.clear_selection()
app.tree.selection_set("all")
h.wait(2.5)
ecran("analyse-0", analyse_lancer=(btn("Analyser"), "analyse-1"))
fini = {}
app.analyze_metadata(done=lambda: fini.setdefault("ok", True))
h.wait(0.15)
n = 1
while not fini.get("ok") and n < 8:
    for w in fenetres():
        if w not in pile:
            placer(w)
    if fenetres():
        ecran(f"analyse-{n}", 300)
        n += 1
h.wait(60, lambda: fini.get("ok"))
h.wait(1)
for w in fenetres():
    w.destroy()
ecran(f"analyse-{n}", analyse_statut=([4, H - 27, 420, 24], None), analyse_stats=(btn("Statistiques"), "stats"))
btn("Statistiques").invoke()
h.wait(5, lambda: h.toplevels("Statistiques"))
w = h.toplevels("Statistiques")[0]
placer(w, 60, 1080, 725)
h.wait(2.5)
cv = next(c for c in h.walk(w) if c.winfo_class() == "Canvas")
ecran("stats", stats_chiffres=([rect(cv)[0], rect(cv)[1], rect(cv)[2], 186], None), stats_suite=(rect(cv), "stats-1"))
for n in range(1, 7):
    cv.yview_scroll(3, "units")
    ecran(f"stats-{n}", 110 if n < 6 else 0, **({"stats_bas": (cv, None), "stats_fermer": (fermer(w), "carte-0")} if n == 6 else {}))
w.destroy()
h.wait(0.4)
ecran("carte-0", carte_ouvrir=(btn("Carte"), "carte"))
btn("Carte").invoke()
h.wait(5, lambda: h.toplevels("Carte"))
w = h.toplevels("Carte")[0]
placer(w, 60, 1180, 715)
import gc  # noqa: E402
g = next(o for o in gc.get_objects() if isinstance(o, ip.GeoWindow))
h.wait(0.5)
i0 = g.tree.get_children()[0]
ecran("carte", carte_plan=(g.map, None), carte_lieu=(ligne(g.tree, i0), "carte-lieu"))
g.tree.selection_set(i0)
h.wait(1)
ecran("carte-lieu", carte_grille=(bouton(w, "Afficher les photos"), None), carte_fermer=(fermer(w), "dossier-0"))
w.destroy()

# ── 8. Doublons et comparaison ──────────────────────────────────────────────────────────
h.wait(0.4)
ecran("dossier-0", dossier_ouvrir=(btn("Dossier"), "dossier"))
app.mode_var.set(ip.MODE_FOLDER)
app.set_mode(ip.MODE_FOLDER)
app.open_folder(h.folder)
h.wait(5, lambda: app.total > 0)
app.recursive_var.set(True)
app._on_recursive_toggle()
h.wait(5, lambda: app.total == 44)
h.wait(2.5)
ecran("dossier", dossier_doublons=(btn("Doublons"), "doublons"))
app.find_duplicates()
dup = None


def trouver():
    global dup
    dup = next((o for o in gc.get_objects() if isinstance(o, ip.DuplicatesWindow)), None)
    return dup is not None


h.wait(40, trouver)
placer(dup.win, 60, 1200, 715)
h.wait(1)
gi = next(i for i, x in enumerate(dup.report.groups) if x.level == "identique")
ecran("doublons", doublons_liste=(dup.tree, None), doublons_paire=(union(ligne(dup.tree, f"g{gi}"), ligne(dup.tree, f"g{gi}e1")), "doublons-paire"))
dup.tree.selection_set((f"g{gi}e0", f"g{gi}e1"))
h.wait(1.5)
ecran("doublons-paire", doublons_comparer=(dup.btn_cmp, "comparer"))
dup.compare()
h.wait(5, lambda: h.toplevels("Comparer"))
w = h.toplevels("Comparer")[0]
placer(w, 45, 1200, 745)
h.wait(1.5)
ecran("comparer", comparer_images=([rect(w)[0], rect(w)[1] + 50, rect(w)[2], 330], None), comparer_tableau=(next(t for t in h.walk(w) if t.winfo_class() == "Treeview"), None),
      comparer_fermer=(fermer(w), "doublons-fin"))
w.destroy()
h.wait(0.5)
ecran("doublons-fin", doublons_fermer=(fermer(dup.win), "partage-0"))
dup.win.destroy()

# ── 9. Partager et régler ───────────────────────────────────────────────────────────────
h.wait(0.5)
ecran("partage-0", partage_groupe=(union(btn("Diaporama"), btn("Panier")), None), partage_exporter=(btn("Exporter"), "export"))


def exporter(w):
    placer(w)
    ecran("export", export_formats=(union(bouton(w, "CSV"), bouton(w, "Galerie HTML")), None), export_galerie=(bouton(w, "Galerie HTML"), "export-html"))
    bouton(w, "Galerie HTML").invoke()
    ecran("export-html", export_fermer=(bouton(w, "Annuler"), "theme"))
    w.destroy()


btn("Exporter").invoke()
h.wait(5, lambda: h.toplevels("Exporter"))
exporter(h.toplevels("Exporter")[0])
h.wait(0.5)
ecran("theme", theme_bouton=(app.btn_theme, "sombre"), theme_lecture=(etiquette(root, "Lecture seule"), None))
app.set_theme("dark")
h.wait(2)
ecran("sombre", sombre_grille=(app.canvas, None))
