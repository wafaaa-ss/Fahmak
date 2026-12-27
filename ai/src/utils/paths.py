"""Portable paths for local development and Colab; no environment side effects."""
import os
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]

def configured_path(variable: str, default: str) -> Path:
    path = Path(os.getenv(variable, default)).expanduser()
    return path.resolve() if path.is_absolute() else (AI_ROOT / path).resolve()

DATA_DIR = configured_path('FAHMAK_DATA_DIR', 'data')
MODELS_DIR = configured_path('FAHMAK_MODELS_DIR', 'models')
