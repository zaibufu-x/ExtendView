"""Windowed launcher: double-click this file (or run ``pythonw run.pyw``).

Keeping it as ``.pyw`` means Windows opens it with ``pythonw.exe`` and no
console window is shown.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from extendview.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
