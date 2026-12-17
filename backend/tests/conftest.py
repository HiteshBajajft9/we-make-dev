import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
os.environ.setdefault("LISTINGS_SOURCE", "local")
os.environ.setdefault("LLM_PROVIDER", "rules")
