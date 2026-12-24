"""Banc de fermeture (V4, anomalie A19) : ouvre et ferme iphotor plusieurs fois, à des moments variés.

Chaque essai tourne dans un processus séparé, pour voir aussi les erreurs écrites à la fin du
processus (destructeurs Tk appelés depuis un fil de travail : « main thread is not in main loop »).

Cas essayés, en boucle :
  repos       fermeture une fois la grille affichée et les vignettes chargées ;
  vignettes   fermeture pendant le chargement des vignettes (aussitôt après l'ouverture) ;
  analyse     fermeture pendant l'analyse des métadonnées (EXIF, GPS) ;
  visionneuse fermeture avec la visionneuse et la carte ouvertes.

Lancement : python3 tests/fermeture_gui.py [nombre d'essais par cas, 5 par défaut]
Nécessite un affichage. Résultat : une ligne par essai, puis RÉSULTAT ; code de sortie 1 en cas d'échec.
"""

from __future__ import annotations

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = ("repos", "vignettes", "analyse", "visionneuse")
MARKERS = ("main thread is not in main loop", "Traceback", "TclError", "Exception ignored")


def child(case: str) -> int:
    sys.path.insert(0, HERE)
    from gui_harness import Harness, display_available
    if not display_available():
        print("pas d'affichage")
        return 0
    h = Harness()
    app = h.start()
    if case == "repos":
        h.wait(4, lambda: len(app.tile_images) >= 90)
    elif case == "vignettes":
        h.wait(0.05)
    elif case == "analyse":
        app.analyze_metadata()
        h.wait(0.4)
    elif case == "visionneuse":
        h.wait(2, lambda: len(app.tile_images) >= 20)
        app.open_viewer(0)
        h.wait(1)
        app.open_map()
        h.wait(1)
    h.stop()
    print("tk-errors:", len(h.errors))
    h.cleanup()
    return 0


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    fails = total = 0
    for case in CASES:
        for i in range(1, n + 1):
            total += 1
            p = subprocess.run([sys.executable, os.path.abspath(__file__), "--enfant", case],
                               capture_output=True, text=True, timeout=180)
            out = p.stdout + p.stderr
            bad = [m for m in MARKERS if m in out]
            tk_err = "tk-errors: 0" not in p.stdout and "pas d'affichage" not in p.stdout
            ok = p.returncode == 0 and not bad and not tk_err
            fails += not ok
            print(("OK   " if ok else "ÉCHEC") + f" {case} #{i}"
                  + ("" if ok else f"  (code {p.returncode}, {', '.join(bad) or 'erreur Tk'})"), flush=True)
            if not ok:
                print("     " + "\n     ".join(out.strip().splitlines()[-8:]), flush=True)
    print(f"\nRÉSULTAT : {total - fails}/{total} fermetures sans erreur")
    return 1 if fails else 0


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--enfant":
        sys.exit(child(sys.argv[2]))
    sys.exit(main())
