import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def pytest_sessionstart(session):
    """Generate the corpus and golden set if they are missing (they are deterministic, so CI can rebuild them)."""
    if not (ROOT / "evals" / "golden.json").exists() or not (ROOT / "corpus").exists():
        subprocess.run([sys.executable, "make_corpus.py"], cwd=ROOT, check=True)
