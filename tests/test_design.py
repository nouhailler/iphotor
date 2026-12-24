"""Tests du design system Photo Library Studio (iphotorlib/design.py) — V3, étape 2.

Sans affichage : vérifie que les jetons sont complets, cohérents entre les thèmes et lisibles.
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from iphotorlib import design  # noqa: E402

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


class DesignTokens(unittest.TestCase):
    def test_palettes_same_roles(self):
        self.assertEqual(design.missing_roles(), set())

    def test_colors_are_hex(self):
        for name, pal in design.PALETTES.items():
            for role, value in pal.items():
                self.assertRegex(value, HEX, f"{name}.{role}")
        for value in design.YEAR_STOPS:
            self.assertRegex(value, HEX)

    def test_contrast(self):
        for name in design.THEMES:
            self.assertEqual(design.contrast_failures(name), [], name)

    def test_studio_palette_validated(self):
        """Les couleurs validées par l'auteur restent celles du thème sombre."""
        d = design.STUDIO_DARK
        expected = {"bg": "#151922", "bg2": "#1B222D", "panel": "#222B38", "surface": "#2B3645",
                    "border": "#394657", "accent": "#4B9BE8", "accent2": "#42BFA0", "text": "#F1F4F8",
                    "muted": "#A5B1C0", "warning": "#E5A34B", "error": "#E16B70"}
        for role, value in expected.items():
            self.assertEqual(d[role].upper(), value, role)

    def test_contrast_function(self):
        self.assertAlmostEqual(design.contrast("#FFFFFF", "#000000"), 21.0, places=1)
        self.assertAlmostEqual(design.contrast("#777777", "#777777"), 1.0, places=3)

    def test_type_scale_minimum(self):
        for key, (size, weight) in design.TYPE_SCALE.items():
            self.assertGreaterEqual(size, 9, key)
            self.assertIn(weight, ("normal", "bold"), key)

    def test_legacy_roles_present(self):
        """Tous les rôles de couleur cités par iphotor.py existent dans les deux palettes."""
        with open(os.path.join(ROOT, "iphotor.py"), encoding="utf-8") as fh:
            src = fh.read()
        used = set(re.findall(r'COLORS\["([a-z_0-9]+)"\]', src)) | set(re.findall(r'\bc\["([a-z_0-9]+)"\]', src))
        for name, pal in design.PALETTES.items():
            self.assertEqual(sorted(used - set(pal)), [], name)

    def test_default_theme(self):
        self.assertIn(design.DEFAULT_THEME, design.THEMES)


if __name__ == "__main__":
    unittest.main()
