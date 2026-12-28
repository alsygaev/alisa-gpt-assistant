"""Alisa GPT Assistant. Runtime adapters are assembled from a pinned Git tree."""
from pathlib import Path

__version__ = "0.3.12"
REPOSITORY = "alsygaev/alisa-gpt-assistant"
PROJECT = Path(__file__).resolve().parents[1]
DEVELOPMENT = (PROJECT / "tools" / "prepare.py").is_file()
ROOT = PROJECT / "build" / "app" if DEVELOPMENT else PROJECT
if DEVELOPMENT:
    # Local source always takes precedence over assembled platform adapters.
    __path__.append(str(ROOT / "alisa_cli"))
