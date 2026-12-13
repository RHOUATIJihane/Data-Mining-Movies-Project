"""Stage 1 of the pipeline: INGEST.

Scrapes TMDB, The Numbers and Rotten Tomatoes and returns the data as
DataFrames. Nothing is written to disk here: saving is the last step of the
pipeline (see pipeline.py, which is the file you run).
"""

import os
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from movies_pipeline.config import load_config  # CHANGED

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

load_dotenv()

YEARS = list(range(2019, 2027))  # 2019 to 2026 included
SOURCES = ("numbers", "tmdb", "rt")

# TMDB
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
TMDB_BASE_URL = "https://api.themoviedb.org/3"

# The Numbers
NUMBERS_BASE_URL = "https://www.the-numbers.com"
NUMBERS_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/117.0"
}

# Rotten Tomatoes
RT_BASE_URL = "https://www.rottentomatoes.com/m"
# Only TMDB films with at least this many votes are looked up on Rotten
# Tomatoes. Replace select_rt_titles() if your own cleaning rules differ.
RT_MIN_VOTES = 100
RT_COLUMNS = [
    "Title",
    "Summary",
    "Director",
    "Producer",
    "Distributor",
    "Genre",
    "Original Language",
    "Release Date(Streaming)",
    "Runtime",
]

# Where the raw data is saved (by the last pipeline step)
RAW_FILES = {
    "tmdb": "data/raw/tmdb/tmdb_raw_2019_2026.csv",
    "numbers": "data/raw/numbers/the_numbers_worldwide_all_years.csv",
    "rt": "data/raw/rotten_tomatoes/rotten_tomatoes_raw.csv",
}

# The frozen copy lives in DATA_DIR / "frozen"
DATA_DIR = load_config().data_dir  # CHANGED (was Path("."), which is not the data folder)
FROZEN_FILES = {
    "tmdb": "tmdb.csv",
    "numbers": "numbers.csv",
    "rt": "rotten.csv",
}


# ---------------------------------------------------------------------------
# Frozen data (used when there is no network)
# ---------------------------------------------------------------------------


def load_frozen(data_dir: Path) -> dict[str, pd.DataFrame]:  # CHANGED (type hint)
    """Load the three frozen film datasets: TMDB, The Numbers and Rotten Tomatoes."""

    frozen = Path(data_dir) / "frozen"

    return {
        "tmdb": pd.read_csv(frozen / FROZEN_FILES["tmdb"]),
        "numbers": pd.read_csv(frozen / FROZEN_FILES["numbers"]),
        "rt": pd.read_csv(frozen / FROZEN_FILES["rt"]),
    }


def _frozen(source):

    df = load_frozen(DATA_DIR)[source]  # CHANGED (load_frozen returns a dict)
    print(f"[{source}] loaded {len(df)} films from {DATA_DIR / 'frozen'}")
    return df


# ---------------------------------------------------------------------------
# TMDB
# ---------------------------------------------------------------------------


def get_tmdb_page(year, page):
    """Fetch one page of results for movies released in a given year."""
    params = {
        "api_key": TMDB_API_KEY,
        "primary_release_year": year,
        "sort_by": "popularity.desc",
        "page": page,
    }
    response = requests.get(f"{TMDB_BASE_URL}/discover/movie", params=params, timeout=30)
    try:  # CHANGED
        response.raise_for_status()
    except requests.HTTPError:
        # The original message contains the API key (it is in the address): do not show it.
        raise RuntimeError(f"TMDB answered with HTTP {response.status_code}") from None
    return response.json()


def scrape_tmdb_year(year, limit=None):
    """Fetch the movies of a given year (max 500 pages / 10,000 movies).

    Stops as soon as `limit` movies are gathered."""
    first_page = get_tmdb_page(year, 1)
    total_pages = min(first_page["total_pages"], 500)

    # print(f"\n=== Year {year}: {first_page['total_results']} movies found, {total_pages} pages to fetch ===")

    rows = []
    for page in range(1, total_pages + 1):
        data = first_page if page == 1 else get_tmdb_page(year, page)
        for movie in data["results"]:
            rows.append(
                {
                    "tmdb_id": movie.get("id"),
                    "title": movie.get("title"),
                    "original_title": movie.get("original_title"),
                    "popularity": movie.get("popularity"),
                    "vote_average": movie.get("vote_average"),
                    "vote_count": movie.get("vote_count"),
                    "release_date": movie.get("release_date"),
                    "original_language": movie.get("original_language"),
                    "genre_ids": movie.get("genre_ids"),
                    "adult": movie.get("adult"),
                }
            )

        if page % 50 == 0:
            print(f"  Page {page}/{total_pages} done...")
        if limit is not None and len(rows) >= limit:
            # print(f"  Limit of {limit} reached, stopping")
            break
        time.sleep(0.05)

    return pd.DataFrame(rows[:limit])


def ingest_tmdb(limit=None):
    """`limit` is the total number of movies to gather, starting with the most recent year."""
    if not TMDB_API_KEY:
        raise RuntimeError("TMDB_API_KEY is missing. Add it to your .env file.")
    print("scraping tmdb ....")
    frames, total = [], 0
    for year in reversed(YEARS):  # CHANGED (2026 first, so the limit applies to recent movies)
        remaining = None if limit is None else limit - total
        if remaining is not None and remaining <= 0:
            break
        df = scrape_tmdb_year(year, remaining)
        frames.append(df)
        total += len(df)

    print("tmdb scraped successfully")
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------------------
# The Numbers
# ---------------------------------------------------------------------------


def get_title_from_movie_page(movie_url):
    """Return the full title shown on a movie page (list titles can be cut off)."""
    try:
        response = requests.get(movie_url, headers=NUMBERS_HEADERS, timeout=15)
        response.raise_for_status()

        h1 = BeautifulSoup(response.text, "html.parser").find("h1")
        return h1.get_text(strip=True) if h1 else None

    except requests.ConnectionError:
        raise  # no network: handled in ingest()
    except requests.RequestException as e:
        print("   Error:", e)
        return None


def scrape_numbers_year(year, limit=None):
    """Return the worldwide box office rows for one year (at most `limit`)."""
    url = (
        f"{NUMBERS_BASE_URL}/box-office-records/worldwide/all-movies/cumulative/released-in-{year}"
    )
    response = requests.get(url, headers=NUMBERS_HEADERS, timeout=15)

    print("scraping number ....")
    response.raise_for_status()

    table = BeautifulSoup(response.text, "html.parser").find("table")
    if table is None:
        print(f"No table found for {year}. Skipping...")
        return []

    movies = []
    for row in table.find_all("tr"):
        cells = row.find_all("td")

        # Header rows use <th>, so they have no <td> and are skipped here
        if len(cells) < 6:
            continue

        link = cells[1].find("a")
        movies.append(
            {
                "rank": cells[0].get_text(strip=True),
                "title": cells[1].get_text(strip=True),
                "worldwide_box_office": cells[2].get_text(strip=True),
                "domestic_box_office": cells[3].get_text(strip=True),
                "international_box_office": cells[4].get_text(strip=True),
                "domestic_share": cells[5].get_text(strip=True),
                "url": urljoin(NUMBERS_BASE_URL, link["href"]) if link else None,
            }
        )

    movies = movies[:limit]

    # Visit each movie page to get the full title
    for i, movie in enumerate(movies, start=1):
        movie["title_url"] = get_title_from_movie_page(movie["url"]) if movie["url"] else None
        movie["release_year"] = year
        time.sleep(1.5)

    print("numbers scraped successfully")
    return movies


def ingest_numbers(limit=None):
    """`limit` is the total number of movies to gather over all years."""
    all_movies = []
    for year in YEARS:
        remaining = None if limit is None else limit - len(all_movies)
        if remaining is not None and remaining <= 0:
            break

        all_movies.extend(scrape_numbers_year(year, remaining))
    return pd.DataFrame(all_movies)


# ---------------------------------------------------------------------------
# Rotten Tomatoes
# ---------------------------------------------------------------------------


def normalize_string(text):
    """Turn a movie title into a Rotten Tomatoes URL slug."""
    text = str(text).lower()
    text = re.sub(r"[^a-z0-9\s]", "", text)  # remove symbols
    return re.sub(r"\s+", "_", text)  # spaces -> _


def get_text(soup, tag, attrs):
    """Return the text of the first matching element, or an empty string."""
    element = soup.find(tag, attrs=attrs)
    return element.get_text(strip=True) if element else ""


def scrape_rt_movie(slug):
    """Scrape the details of one Rotten Tomatoes movie page."""
    response = requests.get(f"{RT_BASE_URL}/{slug}", timeout=15)

    soup = BeautifulSoup(response.text, "html.parser")

    details = {
        "Title": get_text(
            soup, "rt-text", {"slot": "title", "size": "1.25,1.75", "context": "heading"}
        ),
        "Summary": get_text(soup, "rt-text", {"data-qa": "synopsis-value"}),
        "Critics score": get_text(soup, "rt-text", {"slot": "critics-score"}),
        "Critics reviews": get_text(soup, "rt-link", {"slot": "critics-reviews"}),
        "Audience score": get_text(soup, "rt-text", {"slot": "audience-score"}),
        "Audience reviews": get_text(soup, "rt-link", {"slot": "audience-reviews"}),
    }

    # The remaining fields vary from one movie to another, so loop over all of them
    for item in soup.find_all("div", class_="category-wrap", attrs={"data-qa": "item"}):
        key = item.find("dt", class_="key")
        value = item.find("dd", attrs={"data-qa": "item-value-group"})
        if key and value:
            details[key.get_text().replace("\n", "")] = value.get_text().replace("\n", "")

    return details


def select_rt_titles(tmdb):
    """Choose which TMDB films to look up on Rotten Tomatoes."""
    films = tmdb[pd.to_numeric(tmdb["vote_count"], errors="coerce") >= RT_MIN_VOTES]
    return films["title"].dropna().drop_duplicates().tolist()


def ingest_rotten_tomatoes(tmdb, limit=None):
    """`limit` is the number of films to find."""
    titles = select_rt_titles(tmdb)
    print("scraping rotten...")

    rows, found = [], 0
    for i, title in enumerate(titles, start=1):
        slug = normalize_string(title)

        # print(f"[{i}/{len(titles)}] {slug}")

        try:
            details = scrape_rt_movie(slug)
        except requests.ConnectionError:
            raise  # no network: handled in ingest()
        except requests.RequestException as e:
            print("   Error:", e)
            continue

        rows.append(details)
        if details["Title"]:
            found += 1
            if limit is not None and found >= limit:
                # print(f"Limit of {limit} films reached, stopping")
                break

    df = pd.DataFrame(rows)
    extra_columns = [c for c in df.columns if c not in RT_COLUMNS]
    print("rotten scraped successfully")
    return df.reindex(columns=RT_COLUMNS + extra_columns)


# ---------------------------------------------------------------------------
# Stage entry point
# ---------------------------------------------------------------------------


def _run(source, frozen, scrape):
    if frozen:
        return _frozen(source)
    try:
        return scrape()
    except requests.ConnectionError:
        # The error text is not printed: it can contain the API key
        print(f"[{source}] no network connection, loading frozen data")
        return _frozen(source)


def ingest(sources=SOURCES, frozen=False, limits=None):
    """Return {source: DataFrame}. Writes nothing to disk.

    `limits` maps a source to the amount of data after which scraping stops,
    e.g. {"tmdb": 500}. Limits do not apply to frozen data.
    """
    limits = limits or {}
    if "rt" in sources and "tmdb" not in sources:
        raise ValueError("'rt' needs 'tmdb': the films to look up come from the TMDB data")

    data = {}

    if "tmdb" in sources:
        data["tmdb"] = _run("tmdb", frozen, lambda: ingest_tmdb(limits.get("tmdb")))
    if "numbers" in sources:
        data["numbers"] = _run("numbers", frozen, lambda: ingest_numbers(limits.get("numbers")))
    if "rt" in sources:
        data["rt"] = _run(
            "rt", frozen, lambda: ingest_rotten_tomatoes(data["tmdb"], limits.get("rt"))
        )
    print("ingestion finished successfully")
    return data
