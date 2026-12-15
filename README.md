# Movie Data Integration and Exploratory Analysis

![tests](https://github.com/RHOUATIJihane/Data-Mining-Movies-Project/actions/workflows/tests.yml/badge.svg)

## Overview

This project focuses on collecting, cleaning, integrating, and analyzing movie data from three different sources:

- **TMDB (The Movie Database)**: movie metadata, popularity, ratings, vote counts, genres, original languages, and other movie attributes.
- **The Numbers**: domestic and worldwide box-office revenues.
- **Rotten Tomatoes**: critics' and audience ratings.

The main objective is to combine these heterogeneous datasets into an integrated dataset that can be used to explore relationships between movie characteristics, box-office performance, and audience and critics' evaluations.

The project covers the complete data preparation workflow, from web scraping and data cleaning to record matching, dataset integration, and exploratory data analysis.

## Project Objectives

The main objectives are:

- Collect movie data from multiple sources.
- Clean and standardize the collected datasets.
- Analyze the similarities between movie titles across sources.
- Identify matching records and integrate the datasets.
- Preserve source-specific information and ensure data traceability.
- Explore movie characteristics, box-office revenues, and ratings through statistical analysis and visualizations.

## Data Sources

| Source | Description | Main Purpose |
|---|---|---|
| TMDB | Movie metadata and user ratings | Analyze movie characteristics, popularity, and audience ratings |
| The Numbers | Movie box-office data | Study domestic and worldwide box-office performance |
| Rotten Tomatoes | Critics' and audience evaluations | Compare critics' opinions with audience ratings |

The raw data collected from these sources is stored separately from the cleaned datasets and the intermediate and final integration results.

## Repository Structure

```
.
├── .github/
│   └── workflows/
│       ├── tests.yml           # tests on every push and pull request
│       └── refresh.yml         # daily refresh of the master table
├── data/
│   ├── raw/                    # data collected by the scraping scripts
│   ├── frozen/                 # frozen copy of the three sources (offline mode)
│   ├── processed/              # cleaned datasets written by the pipeline
│   ├── master/
│   │   └── merged_db.csv       # final integrated table (refreshed by GitHub)
│   └── merged/                 # intermediate results of the notebooks
│
├── src/
│   ├── movies_pipeline/        # the code, as importable functions
│   │   ├── config.py           # reads config.toml
│   │   ├── ingest.py           # stage 1: frozen files or scraping / API
│   │   ├── validate.py         # raw, cleaned and master schemas
│   │   ├── transform.py        # cleaning rules
│   │   ├── matching.py         # matching and merging of the three sources
│   │   └── pipeline.py         # runs all stages (the file you run)
│   ├── scraping/
│   ├── cleaning/
│   ├── merging/
│   └── eda/
│
├── tests/
│   ├── test_config.py
│   ├── test_matching.py
│   ├── test_pipeline.py
│   └── test_transform.py
├── Project description/
├── video/
├── config.toml                 # project settings
├── pyproject.toml              # packages the project needs
├── uv.lock                     # exact versions that were installed
├── requirements.txt
├── README.md
└── .gitignore
```

## Installation

You need Python 3.11 or newer. With uv, one command is enough:

```bash
uv sync
```

With conda:

```bash
conda create -n movies python=3.12
conda activate movies
pip install -e . --group dev
```

With conda, just remove `uv run` from the commands below.

## How to run

The recommended way is the pipeline (see **Movie Data Pipeline** below).

The cleaning rules are functions in `src/movies_pipeline/transform.py`. For example, to
clean the box office file:

```bash
uv run python -c "import pandas as pd; from movies_pipeline.transform import clean_numbers; print(clean_numbers(pd.read_csv('data/raw/numbers/the_numbers_worldwide_all_years.csv')).head())"
```

To follow the step-by-step notebook workflow of the first practicals, run the files in this
order. You can open the `.py` and `.ipynb` files in VS Code, or start `uv run jupyter lab`.

1. `src/scraping`: run all the scraping scripts. The Rotten Tomatoes script must be run last, because it looks up movies from the data collected from TMDB. The CSV files are saved in `data/raw`.
2. `src/cleaning`: clean the collected datasets. The CSV files are saved in `data/processed`.
3. `src/merging`: merge the datasets from the different sources. The CSV files are saved in `data/merged`.
4. `src/eda`: exploratory analysis and visualizations on the merged datasets.

## Tests

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

These are the same three commands that GitHub runs on every push.

## What the columns mean

In `tmdb_clean.csv`, each movie has an id (`tmdb_id`), a title and an original title, a
release date with its year, a list of genre ids, a popularity score, the average vote
(from 0 to 10) with the number of votes, and the original language.

In `the_numbers_worldwide_cleaned.csv`, each movie has a rank, a title and a year (both read
from the movie link), and three amounts in US dollars: domestic, international and worldwide.
`domestic_share` is the part of the worldwide amount made in the US, in percent.

In `rotten_tomatoes_cleaned.csv`, each movie has a title, a genre, a director, a language and
a summary. The critics score and the audience score go from 0 to 100, and we also keep the
number of critics reviews and the number of audience ratings. `is_audience_rating_verified`
says if the audience ratings are verified. The release date is split into year, month and
day, and the runtime into hours and minutes.

The master table joins the three sources with the title and the release year. The columns
`in_tmdb`, `in_numbers` and `in_rotten` say which sources contain the movie, and `n_sources`
counts them. All other columns start with the name of their source.

## Settings

The project settings are in `config.toml`. `data_dir` is the folder of the data (it can also
be set with the `DATA_DIR` environment variable). `similarity_threshold` is the minimum
similarity, in percent, between two titles to say that they are the same movie. With 100, the
titles must be exactly the same once normalized (lowercase, no accents, no punctuation).

## API keys

The TMDB API needs a key. Locally, create a file named `.env` at the root of the project. It
is listed in `.gitignore` and must never be committed:

```
TMDB_API_KEY=your_key_here
```

On GitHub, the key is stored as the repository secret `TMDB_API_KEY`
(Settings > Secrets and variables > Actions). If the key is missing, the pipeline stops with
a clear message instead of failing later.

## Movie Data Pipeline

The movie data pipeline automates the collection, validation, cleaning, and integration of movie datasets from three sources: **TMDB, The Numbers, and Rotten Tomatoes**.

It consists of six main stages:

1. **Ingestion:** Loads the frozen CSV files (frozen mode), retrieves fresh data through the API and scraping (api mode), or loads the frozen files and updates the TMDB part through its API (refresh mode).
2. **Raw Validation:** Checks the structure and quality of the original datasets.
3. **Data Cleaning:** Cleans and standardizes each dataset independently.
4. **Cleaned Validation:** Ensures the cleaned datasets satisfy the expected constraints.
5. **Data Integration:** Matches and combines the three datasets into a unified master database, followed by master validation.
6. **Storage:** Saves the cleaned datasets in `data/processed/` and the final integrated dataset in `data/master/`. Nothing is saved if a validation fails.

### Running the Pipeline

Run offline using the frozen datasets:

```bash
uv run python -m movies_pipeline.pipeline --source frozen
```

Refresh TMDB only (frozen copy of the three sources, plus fresh TMDB data; needs `TMDB_API_KEY`).
This is what runs every morning on GitHub:

```bash
uv run python -m movies_pipeline.pipeline --source refresh --limit 500
```

Scrape the three sites (slow):

```bash
uv run python -m movies_pipeline.pipeline --source api --limit 500
```

### Output Files

- `data/processed/tmdb_cleaned.csv`
- `data/processed/numbers_cleaned.csv`
- `data/processed/rotten_cleaned.csv`
- `data/master/merged_db.csv`

The pipeline uses logging to monitor execution and returns the path to the final master database.

## Automation

Two GitHub Actions workflows run the project:

- **tests** runs on every push and on every pull request. It installs the project from `uv.lock` on a clean machine, then runs `ruff check`, `ruff format --check` and `pytest`. The badge at the top of this file shows the result.
- **refresh data** runs every day at 05:17 UTC, and can also be started by hand from the Actions tab (button "Run workflow"). It loads the frozen copy of the three sources, fetches the latest 500 movies from the TMDB API, adds them to the frozen TMDB data (a fresh row replaces an older one), rebuilds and validates the master table, and commits `data/master/merged_db.csv` if it changed. The commit is made by `github-actions[bot]`. If nothing changed, the log says "No new data." and nothing is committed.

The results are visible in the **Actions** tab of the repository. The TMDB key is stored as the repository secret `TMDB_API_KEY` and is never written in a file (see **API keys**). The Numbers and Rotten Tomatoes are scraped sites: scraping them is slow and depends on their rules, so they are not refreshed automatically and stay a frozen copy.

## Application

A Streamlit application shows the film indicators (international share of the box office, critic-audience gap, effect of the release month), a film explorer and the quality of the data. It reads `data/master/merged_db.csv`, which the scheduled workflow refreshes. To start it:

```bash
uv sync
uv run streamlit run app/streamlit_app.py
```

Then open http://localhost:8501. The banner at the top turns red when the most recent film of the table is more than 30 days old.