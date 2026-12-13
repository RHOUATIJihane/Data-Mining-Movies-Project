"""Run the complete movie data pipeline.

Examples:
    uv run python -m movies_pipeline.pipeline --source frozen
    uv run python -m movies_pipeline.pipeline --source api --limit 500
    uv run python -m movies_pipeline.pipeline --source refresh --limit 500
"""

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd
import pandera.errors
import requests

from movies_pipeline import ingest, matching, transform, validate
from movies_pipeline.config import load_config

# ============================================================
# CONFIGURATION
# ============================================================

config = load_config()

DATA_DIR = config.data_dir

# Raw data validators
RAW_VALIDATORS = {
    "tmdb": validate.validate_tmdb,
    "numbers": validate.validate_numbers,
    "rt": validate.validate_rotten,
}

# Cleaning functions
CLEANERS = {
    "tmdb": transform.clean_tmdb,
    "numbers": transform.clean_numbers,
    "rt": transform.clean_rotten_tomatoes,
}

# Cleaned data validators
CLEANED_VALIDATORS = {
    "tmdb": validate.validate_tmdb_cleaned,
    "numbers": validate.validate_numbers_cleaned,
    "rt": validate.validate_rotten_cleaned,
}


# Output filenames
OUTPUT_FILES = {
    "tmdb": "tmdb_cleaned.csv",
    "numbers": "numbers_cleaned.csv",
    "rt": "rotten_cleaned.csv",
}


# ============================================================
# PIPELINE
# ============================================================
logger = logging.getLogger(__name__)


def merge_raw(existing: pd.DataFrame, fresh: pd.DataFrame, key: str) -> pd.DataFrame:
    """Add the fresh rows to the existing ones. When a row is in both, keep the fresh one."""
    if fresh.empty:
        return existing
    fresh = fresh.copy()
    # The frozen CSV stores the genres as text, so the fresh rows must look the same.
    fresh["genre_ids"] = fresh["genre_ids"].astype(str)
    merged = pd.concat([existing, fresh], ignore_index=True)
    merged = merged.drop_duplicates(subset=key, keep="last")
    return merged.sort_values(key).reset_index(drop=True)


def run(
    source: str = "frozen",
    data_dir: Path = DATA_DIR,
    limit: int = 500,
) -> Path:
    """Ingest, validate, clean, validate, merge, and save the movie datasets.

    Returns the path of the master table.
    """
    data_dir = Path(data_dir)
    processed_dir = data_dir / "processed"
    master_dir = data_dir / "master"

    logger.info("Starting movie pipeline with source: %s", source)

    # --------------------------------------------------------
    # 1. INGEST
    # --------------------------------------------------------

    logger.info("Step 1: Ingesting data")

    if source == "frozen":
        raw_data = ingest.load_frozen(data_dir)

    elif source == "api":
        limits = {name: limit for name in CLEANERS}
        raw_data = ingest.ingest(
            frozen=False,
            limits=limits,
        )

    elif source == "refresh":
        # The frozen copy of the three sources, with TMDB brought up to date by its API.
        # The Numbers and Rotten Tomatoes are scraped sites: they stay frozen.
        raw_data = ingest.load_frozen(data_dir)
        try:
            fresh = ingest.ingest_tmdb(limit)
        except requests.ConnectionError:
            # The original message contains the API key, so it is not shown.
            raise RuntimeError("No network connection: TMDB could not be refreshed.") from None
        raw_data["tmdb"] = merge_raw(raw_data["tmdb"], fresh, key="tmdb_id")
        logger.info("TMDB refreshed with %d fresh rows", len(fresh))

    else:
        raise ValueError(f"Unknown source: {source}")

    # --------------------------------------------------------
    # 2. VALIDATE RAW DATA
    # --------------------------------------------------------

    logger.info("Step 2: Validating raw datasets")

    for name, validator in RAW_VALIDATORS.items():
        df = raw_data[name].dropna(how="all").copy()
        raw_data[name] = validator(df)

        logger.info(
            "%s raw data validated: %d rows",
            name,
            len(raw_data[name]),
        )

    # --------------------------------------------------------
    # 3. TRANSFORM / CLEAN
    # --------------------------------------------------------

    logger.info("Step 3: Cleaning datasets")

    cleaned_data = {}

    for name, cleaner in CLEANERS.items():
        cleaned_data[name] = cleaner(raw_data[name])

        logger.info(
            "%s cleaned: %d rows",
            name,
            len(cleaned_data[name]),
        )

    # --------------------------------------------------------
    # 4. VALIDATE CLEANED DATA
    # --------------------------------------------------------

    logger.info("Step 4: Validating cleaned datasets ")

    for name, validator in CLEANED_VALIDATORS.items():
        cleaned_data[name] = validator(cleaned_data[name])

        logger.info(
            "%s cleaned data validated: %d rows",
            name,
            len(cleaned_data[name]),
        )

    # --------------------------------------------------------
    # 5. MERGE DATASETS INTO MASTER AND VALIDATE IT
    # --------------------------------------------------------

    logger.info("Step 5: Merge Datasets into master and validate it ")
    merged_data = matching.clean_master(
        matching.build_master(
            cleaned_data["tmdb"],
            cleaned_data["numbers"],
            cleaned_data["rt"],
            threshold=config.similarity_threshold,
        )
    )

    merged_data = validate.validate_master(merged_data)

    # --------------------------------------------------------
    # 6. SAVE (only when everything is valid)
    # --------------------------------------------------------

    logger.info("Step 6: Saving cleaned datasets")

    processed_dir.mkdir(parents=True, exist_ok=True)

    for name, df in cleaned_data.items():
        output_path = processed_dir / OUTPUT_FILES[name]

        df.to_csv(output_path, index=False)

        logger.info(
            "Saved %s: %d rows -> %s",
            name,
            len(df),
            output_path,
        )

    master_dir.mkdir(parents=True, exist_ok=True)
    master_path = master_dir / "merged_db.csv"
    merged_data.to_csv(master_path, index=False)
    logger.info("Saved master table: %d rows -> %s", len(merged_data), master_path)
    logger.info("Movie pipeline completed successfully.")
    return master_path


# ============================================================
# COMMAND LINE INTERFACE
# ============================================================


def main() -> None:

    parser = argparse.ArgumentParser(description="Run the movie data pipeline.")

    parser.add_argument(
        "--source",
        choices=["frozen", "api", "refresh"],
        default="frozen",
        help="frozen: CSV files. api: scrape the three sites. refresh: frozen copy + fresh TMDB.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=500,
        help="Maximum number of records to retrieve per source.",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    try:
        run(source=args.source, limit=args.limit)
    except (pandera.errors.SchemaError, pandera.errors.SchemaErrors) as error:
        logger.error("Validation failed, nothing was saved:\n%s", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
