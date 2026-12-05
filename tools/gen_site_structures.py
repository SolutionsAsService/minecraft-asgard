#!/usr/bin/env python3
"""Write the translated-structures section of site/structures.html (between the TRANSLATED markers) from tools/from_blueprint.py's DESC.

    python3 tools/gen_site_structures.py

Pictures are site/img/shots/structure-<name>.png from tools/check_structures.py --png. Links are relative.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import from_blueprint as fb  # noqa: E402

PAGE = HERE.parent / "site/structures.html"
A, B = "<!-- TRANSLATED:start -->", "<!-- TRANSLATED:end -->"


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;")


def section():
    h = [A, "  <h2>Translated from the Terraria mod</h2>",
         "  <p>These structures come from the Terraria Asgard mod, so both games share the same world-building. The Terraria blueprints are side-on silhouettes, so each was given depth by a fixed rule (lathe, extrusion or floor plan; see <code>tools/from_blueprint.py</code>). The pictures are isometric renders of the template files, not screenshots from the game.</p>"]
    for sid, (snake, name) in fb.NAMES.items():
        d, c = fb.DESC[sid]
        h.append(f'  <section class="struct" id="{snake}"><h3>{esc(name)}</h3><p>{esc(d)}</p><div class="shots"><figure class="shot"><img src="img/shots/structure-{snake}.png" alt="{esc(name)}, an isometric render of the template." loading="lazy"><figcaption>{esc(c)}</figcaption></figure></div></section>')
    h.append('  <p class="meta">Status: these are generated, linted and read back from their template files; they have not yet been loaded in a server or seen in the game. Placement in a fresh world is untested.</p>')
    h.append(B)
    return "\n".join(h)


def main():
    s = PAGE.read_bytes().decode("utf-8")
    if A in s:
        i, j = s.index(A), s.index(B) + len(B)
        s = s[:i] + section() + s[j:]
    else:                                                    # first run: replace the hand-written section
        i = s.index("  <h2>Translated from the Terraria mod</h2>")
        j = s.index("  <h2>Advancements</h2>")
        s = s[:i] + section() + "\n" + s[j:]
    PAGE.write_bytes(s.encode("utf-8"))
    print("site section written for", len(fb.NAMES), "structures")


if __name__ == "__main__":
    main()
