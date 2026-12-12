"""Run the complete movie data pipeline.
Examples:
    uv run python -m movies_pipeline.pipeline --source frozen
    uv run python -m movies_pipeline.pipeline --source api --limit 500
"""

import argparse
import logging
from pathlib import Path

from movies_pipeline import ingest, matching, transform, validate
from movies_pipeline.config import load_config

# ============================================================
# CONFIGURATION
# ============================================================

config = load_config()

DATA_DIR = config.data_dir
PROCESSED_DIR = DATA_DIR / "processed"
MASTER_DB_OUTPUT = DATA_DIR / "master"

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
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def run(
    source: str = "frozen",
    data_dir: Path = DATA_DIR,
    limit: int = 500,
) -> None:
    """Ingest, validate, clean,validate, and save the movie datasets."""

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
        matching.build_master(cleaned_data["tmdb"], cleaned_data["numbers"], cleaned_data["rt"])
    )

    merged_data = validate.validate_master(merged_data)
    # --------------------------------------------------------
    # 6. SAVE PROCESSED DATA
    # --------------------------------------------------------

    logger.info("Step 6: Saving cleaned datasets")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    for name, df in cleaned_data.items():
        output_path = PROCESSED_DIR / OUTPUT_FILES[name]

        df.to_csv(output_path, index=False)

        logger.info(
            "Saved %s: %d rows -> %s",
            name,
            len(df),
            output_path,
        )
    MASTER_DB_OUTPUT.mkdir(parents=True, exist_ok=True)

    merged_data.to_csv(MASTER_DB_OUTPUT / "merged_db.csv", index=False)
    logger.info("Saved MASTER DB INTO matser")
    logger.info("Movie pipeline completed successfully.")
    return MASTER_DB_OUTPUT / "merged_db.csv"


# ============================================================
# COMMAND LINE INTERFACE
# ============================================================


def main() -> None:

    parser = argparse.ArgumentParser(description="Run the movie data pipeline.")

    parser.add_argument(
        "--source",
        choices=["frozen", "api"],
        default="frozen",
        help="Data source: frozen CSV files or API/scraping.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=500,
        help="Maximum number of records to retrieve per source.",
    )

    args = parser.parse_args()

    run(
        source=args.source,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
