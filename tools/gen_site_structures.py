#!/usr/bin/env python3
"""Write the translated-structures section of site/structures.html (between the TRANSLATED markers) from DESC in tools/from_blueprint.py."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import from_blueprint as fb  # noqa: E402
from shadwlib import translate  # noqa: E402

INTRO = ("These structures come from the Terraria Asgard mod, so both games share the same world-building. The Terraria blueprints are side-on silhouettes, "
         "so each was given depth by a fixed rule (lathe, extrusion or floor plan; see <code>tools/from_blueprint.py</code>). "
         "The pictures are isometric renders of the template files, not screenshots from the game.")

if __name__ == "__main__":
    translate.site(fb, HERE.parent / "site/structures.html", "Translated from the Terraria mod", INTRO, "  <h2>Advancements</h2>")
    print("site section written")
