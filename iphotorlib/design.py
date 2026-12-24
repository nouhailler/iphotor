"""Photo Library Studio Design System (iphotor V3) : jetons graphiques, sans Tkinter.

Toutes les couleurs, tailles de texte, espacements, rayons et dimensions de l'interface sont définis
ici, une seule fois. `iphotor.py` les lit (PALETTES, setup_fonts, Theme) ; aucune fenêtre ne doit
définir sa propre couleur ou sa propre taille. Voir reports/v3/DESIGN_SYSTEM.md.

Les noms de rôles des palettes 2.x sont conservés (aucun appel existant n'est cassé) ; les rôles
ajoutés par la V3 sont signalés « V3 ».
"""

from __future__ import annotations

NAME = "Photo Library Studio"

# ---------------------------------------------------------------------------------------------
# Couleurs
# ---------------------------------------------------------------------------------------------
# Thème sombre « Studio » : palette validée par l'auteur, ajustée pour le contraste (WCAG 2.1 :
# 4,5 pour un texte, 3 pour un contour de commande). Les ajustements sont commentés.
STUDIO_DARK = {
    # fonds et surfaces
    "bg": "#151922",                 # fond principal, grille
    "bg2": "#1B222D",                # V3 : fond secondaire (cartes, barre d'outils, barre d'état)
    "panel": "#222B38",              # panneaux, barre supérieure, dialogues
    "surface": "#2B3645",            # V3 : surfaces interactives (boutons, champs, lignes survolées)
    "surface_hover": "#33404F",      # V3
    "surface_pressed": "#3B495A",    # V3
    "border": "#394657",             # V3 : séparateurs et contours décoratifs (1,5 : pas pour un champ)
    "header": "#151922", "footer": "#1B222D",
    "card": "#1B222D", "card_border": "#2B3645", "card_hover_border": "#5A7FAE",
    "well": "#1B222D", "placeholder": "#2B3645",
    # texte
    "text": "#F1F4F8",               # 15,9 sur bg
    "muted": "#A5B1C0",              # 5,6 sur surface
    "faint": "#6F7C8D",              # 4,1 sur bg : textes de 11 pt et plus seulement
    # accents
    "accent": "#4B9BE8",             # texte d'accent, contour de sélection, focus (4,9 sur panel)
    "accent_fill": "#2F78C8",        # ajusté : blanc sur #4B9BE8 = 2,9 ; sur #2F78C8 = 4,5
    "accent_hover": "#2E6FB8",       # s'assombrit au survol (blanc 5,1)
    "accent_pressed": "#285F9E",
    "accent_soft": "#1F3550",        # rubrique active, sélection dans les listes (texte : 11,3)
    "accent_soft_text": "#D2E3FF",
    "on_accent": "#FFFFFF",
    "accent2": "#42BFA0",            # V3 : accent secondaire (disponible, succès, lecture)
    "secondary": "#93A3BC",
    # commandes
    "separator": "#2E3947",
    "field": "#1B222D", "field_border": "#6A7B93",     # ajusté : #394657 = 1,5 sur panel ; ici 3,3
    "button": "#2B3645", "button_border": "#394657", "button_hover": "#33404F", "button_pressed": "#3B495A",
    "ghost_hover": "#2B3645", "ghost_pressed": "#33404F",
    "scroll_thumb": "#394657", "scroll_thumb_hover": "#52627A", "row_hover": "#2B3645",
    # états
    "favorite": "#FF6B86", "star": "#F7C445",
    "warning": "#E5A34B",            # V3 (5,6 sur surface)
    "video": "#E5A34B",
    "error": "#E16B70",              # V3 : sur bg / bg2 (5,5 / 5,0)
    "error_on_surface": "#F08A8F",   # V3 : ajusté, #E16B70 sur surface = 3,8 ; ici 5,1
    "missing": "#E16B70",
    "success": "#42BFA0",
    # superpositions (sur une photo)
    "overlay": "#0B0E13",            # V3 : fond des pastilles posées sur une image (avec transparence)
    "on_overlay": "#FFFFFF",         # V3
    # visionneuse, comparaison, diaporama
    "viewer_bg": "#0E1117", "viewer_text": "#C7CFDA", "shadow": "#000000",
    # carte (V3 : anciennes couleurs en dur de GeoWindow)
    "map_group": "#4A5A8C", "map_single": "#2C3A55", "map_outline": "#FFFFFF",
    "map_route_off": "#666666", "map_mark": "#222222", "map_place_ring": "#111111",
    "map_attrib_bg": "#FFFFFF", "map_attrib_text": "#333333", "map_legend_border": "#BBBBBB",
    "map_card": "#FFFFFF", "map_card_well": "#EEEEEE",
    # texte sur une pastille d'erreur (blanc sur #E16B70 = 3,2 : texte sombre ici)
    "on_error": "#151922",
    # diaporama (fond noir dans les deux thèmes)
    "slideshow_bg": "#000000", "slideshow_text": "#DDDDDD", "slideshow_muted": "#8A94A3",
    "slideshow_error": "#F08A8F",
}

# Thème clair : valeurs 2.x conservées, plus les rôles V3.
STUDIO_LIGHT = {
    "bg": "#F5F6F8", "bg2": "#EEF0F3", "panel": "#FFFFFF",
    "surface": "#F1F3F6", "surface_hover": "#E8EBF0", "surface_pressed": "#DDE2E9", "border": "#E3E6EB",
    "header": "#F5F6F8", "footer": "#F8F9FB",
    "card": "#FFFFFF", "card_border": "#E3E6EB", "card_hover_border": "#BCD0EE",
    "well": "#EEF0F3", "placeholder": "#E2E5EA",
    "text": "#202631", "muted": "#646F7F", "faint": "#A6AEBA",
    "accent": "#3978D5", "accent_fill": "#3672CF", "accent_hover": "#2F6AC4",   # fill ajusté (blanc 4,4 → 4,7)
    "accent_pressed": "#2759A8", "accent_soft": "#E1EBFA", "accent_soft_text": "#1D54A3",
    "on_accent": "#FFFFFF", "accent2": "#17785F", "secondary": "#5D6D85",
    "separator": "#E3E6EB", "field": "#F1F3F6", "field_border": "#DADEE5",
    "button": "#FFFFFF", "button_border": "#D5DAE1", "button_hover": "#F2F4F7",
    "button_pressed": "#E5E9EF", "ghost_hover": "#EDF0F4", "ghost_pressed": "#E1E6ED",
    "scroll_thumb": "#CAD0D8", "scroll_thumb_hover": "#A8B0BC", "row_hover": "#F3F5F8",
    "favorite": "#DE3F5C", "star": "#F0AE1A",
    "warning": "#D97F16", "video": "#D97F16",
    "error": "#CF3F3B", "error_on_surface": "#C23A36", "missing": "#CF3F3B",
    "success": "#2B8F5A",
    "overlay": "#0B0E13", "on_overlay": "#FFFFFF",
    "viewer_bg": "#151922", "viewer_text": "#C7CFDA", "shadow": "#22304A",
    "map_group": "#4A5A8C", "map_single": "#2C3A55", "map_outline": "#FFFFFF",
    "map_route_off": "#666666", "map_mark": "#222222", "map_place_ring": "#111111",
    "map_attrib_bg": "#FFFFFF", "map_attrib_text": "#333333", "map_legend_border": "#BBBBBB",
    "map_card": "#FFFFFF", "map_card_well": "#EEEEEE",
    "on_error": "#FFFFFF",
    "slideshow_bg": "#000000", "slideshow_text": "#DDDDDD", "slideshow_muted": "#8A94A3",
    "slideshow_error": "#F08A8F",
}

# V3 (étape 5) : visionneuse entièrement sombre dans les deux thèmes (barres, panneau d'informations).
# Valeurs tirées du thème sombre ; contraste du texte vérifié sur « bar » et « panel ».
VIEWER = {
    "bg": STUDIO_DARK["viewer_bg"],          # fond de la photo
    "bar": STUDIO_DARK["bg"],                # barre supérieure, informations sous la photo
    "panel": STUDIO_DARK["bg2"],             # panneau d'informations (droite)
    "surface": STUDIO_DARK["surface"],       # boutons du panneau
    "hover": STUDIO_DARK["surface"], "pressed": STUDIO_DARK["surface_hover"],
    "border": STUDIO_DARK["separator"],
    "text": STUDIO_DARK["text"], "muted": STUDIO_DARK["muted"], "faint": STUDIO_DARK["faint"],
    "accent": STUDIO_DARK["accent"], "favorite": STUDIO_DARK["favorite"], "warning": STUDIO_DARK["warning"],
    "error": STUDIO_DARK["error"],
    "chip_bg": STUDIO_DARK["accent_soft"], "chip_text": STUDIO_DARK["accent_soft_text"],
}

PALETTES = {"light": STUDIO_LIGHT, "dark": STUDIO_DARK}
THEMES = ("light", "dark")
DEFAULT_THEME = "dark"          # V3 : thème par défaut au premier lancement (réglage existant respecté)

# Couleurs d'années de la carte (froid → chaud), communes aux deux thèmes.
YEAR_STOPS = ("#3B4CC0", "#2A9D8F", "#E9C46A", "#E76F51", "#9D0208")

# ---------------------------------------------------------------------------------------------
# Typographie
# ---------------------------------------------------------------------------------------------
# Familles par ordre de préférence (Inter : paquet Debian fonts-inter, recommandé).
FONT_FAMILIES = ("Inter", "Segoe UI", "Cantarell", "Noto Sans", "Ubuntu", "Open Sans", "DejaVu Sans",
                 "Liberation Sans")

# Clé de police : (taille en points, graisse). Les tailles en points sont déjà agrandies par le
# bureau sur un écran HiDPI : elles ne passent pas par px(). Aucun texte sous 9 pt.
TYPE_SCALE = {
    "display": (22, "bold"),        # V3 : titre de l'accueil
    "h1": (18, "bold"),             # titres de l'accueil et des fenêtres (16 en 2.x)
    "title": (15, "bold"),          # titre de la vue (13 en 2.x)
    "brand": (14, "bold"),          # nom de l'application
    "h2": (13, "bold"),             # V3 : titre de carte, de section
    "big": (12, "normal"),
    "bold": (10, "bold"),
    "small": (9, "normal"),
    "small_bold": (9, "bold"),
    "caption": (9, "bold"),         # intitulés de section (8 en 2.x)
    "label": (9, "bold"),           # V3 : intitulés de groupe du panneau (EXPLORER…)
    "badge": (9, "bold"),           # pastilles (8 en 2.x)
}
# Polices nommées de Tk (menus, champs, info-bulles…) : (nom, taille, graisse).
TK_NAMED_FONTS = (("TkDefaultFont", 10, "normal"), ("TkTextFont", 10, "normal"),
                  ("TkMenuFont", 10, "normal"), ("TkHeadingFont", 10, "bold"),
                  ("TkCaptionFont", 11, "bold"), ("TkTooltipFont", 9, "normal"),
                  ("TkSmallCaptionFont", 9, "normal"), ("TkIconFont", 10, "normal"))

# ---------------------------------------------------------------------------------------------
# Espacements, rayons, tailles (px avant mise à l'échelle HiDPI par px())
# ---------------------------------------------------------------------------------------------
SPACE = {"xs": 4, "s": 8, "m": 12, "l": 16, "xl": 24, "xxl": 32}
RADIUS = {"s": 4, "m": 8, "l": 12}
ICON = {"list": 16, "toolbar": 20, "top": 24, "empty": 48}
CONTROL_H = {"normal": 32, "compact": 28}
SIDEBAR = {"width": 260, "min": 200, "collapsed": 52}
GRID = {"gutter": 12, "margin": 24}


# ---------------------------------------------------------------------------------------------
# Contraste (WCAG 2.1)
# ---------------------------------------------------------------------------------------------
def _channel(v: float) -> float:
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    c = color.lstrip("#")
    r, g, b = (_channel(int(c[i:i + 2], 16) / 255) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


# Paires que chaque palette doit respecter : (premier plan, fond, seuil).
CONTRAST_RULES = (
    ("text", "bg", 4.5), ("text", "panel", 4.5), ("text", "surface", 4.5), ("text", "accent_soft", 4.5),
    ("muted", "bg", 4.5), ("muted", "panel", 4.5),
    ("on_accent", "accent_fill", 4.5), ("on_accent", "accent_hover", 4.5),
    ("accent", "panel", 3.0), ("accent", "bg", 3.0),
    ("text", "field", 4.5),
    ("error", "bg", 3.0), ("on_overlay", "overlay", 4.5), ("on_error", "missing", 4.5),
    ("slideshow_text", "slideshow_bg", 4.5), ("slideshow_muted", "slideshow_bg", 4.5),
)
# Exigences propres au thème sombre « Studio » (texte d'accent lisible, contour de champ visible,
# erreur lisible sur une surface interactive).
STUDIO_DARK_RULES = (
    ("accent", "panel", 4.5), ("field_border", "panel", 3.0), ("error_on_surface", "surface", 4.5),
    ("muted", "surface", 4.5), ("accent2", "panel", 4.5), ("warning", "surface", 4.5),
)


def contrast_failures(name: str) -> list[tuple[str, str, float, float]]:
    """Paires de la palette `name` qui n'atteignent pas leur seuil : [(avant, fond, rapport, seuil)]."""
    pal = PALETTES[name]
    rules = CONTRAST_RULES + (STUDIO_DARK_RULES if name == "dark" else ())
    out = []
    for fg, bg, minimum in rules:
        ratio = contrast(pal[fg], pal[bg])
        if ratio < minimum:
            out.append((fg, bg, round(ratio, 2), minimum))
    return out


def missing_roles() -> set[str]:
    """Rôles présents dans une palette et absents de l'autre (doit être vide)."""
    a, b = set(STUDIO_LIGHT), set(STUDIO_DARK)
    return a ^ b
