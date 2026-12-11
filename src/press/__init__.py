"""Press Cartacea pipeline (Databricks)."""
from pathlib import Path

# Repository root when running from source (local runs, bundle-synced files on Databricks)
REPO_ROOT = Path(__file__).resolve().parents[2]
