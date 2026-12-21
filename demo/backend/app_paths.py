"""Where the backend finds its input files (override with environment variables)."""
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent                       # project folder: demo/backend -> project root


def first_existing(*paths):
    for p in paths:
        if p and Path(p).exists():
            return Path(p)
    raise FileNotFoundError("Could not find any of: " + ", ".join(str(p) for p in paths if p))


CARDS_CSV = first_existing(os.environ.get("BAGLAM_CARDS"), HERE / "data/phase1_phase2_clean_1200artworks.csv",
                           ROOT / "phase1_phase2_clean_1200artworks.csv",
                           ROOT / "uploads/hearth/f0c68a82-66ac-43ab-8948-8953133717b6")
# Turkish survey cards + bundled images for the 9 survey artworks (built by demo/scripts/build_mock_data.py)
CURATED_JSON = first_existing(os.environ.get("BAGLAM_ARTWORKS"), HERE / "data/artworks.json",
                              HERE.parent / "frontend/src/data/mock.json")
