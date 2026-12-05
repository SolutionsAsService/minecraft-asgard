#!/usr/bin/env python3
"""Read the translated structure templates back from data/asgard/structure/*.nbt, check them and draw them (see shadwlib/translate.py).

    PYTHONPATH=<pylibs> py -3.10 tools/check_structures.py [--ascii] [--png]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import from_blueprint as fb  # noqa: E402
from shadwlib import translate  # noqa: E402

if __name__ == "__main__":
    sys.exit(translate.check(fb, HERE.parent, sys.argv[1:]))
