import sys
from pathlib import Path

# Ensure local src package is importable before site-packages
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
