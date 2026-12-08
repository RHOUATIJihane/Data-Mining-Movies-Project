"""Read the project settings from config.toml (and the DATA_DIR environment variable)."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.toml"


@dataclass(frozen=True)
class Config:
    data_dir: Path
    similarity_threshold: float


def load_config(path: Path | None = None) -> Config:
    """Load the settings. DATA_DIR, when set, wins over the value in the file."""
    path = path or DEFAULT_CONFIG_PATH
    with open(path, "rb") as file:
        raw = tomllib.load(file)

    data_dir = Path(os.environ.get("DATA_DIR") or raw["paths"]["data_dir"])
    if not data_dir.is_absolute():
        data_dir = path.parent / data_dir

    threshold = float(raw["matching"]["similarity_threshold"])
    if not 0 <= threshold <= 100:
        raise ValueError(f"similarity_threshold must be between 0 and 100, got {threshold}")

    return Config(data_dir=data_dir, similarity_threshold=threshold)
