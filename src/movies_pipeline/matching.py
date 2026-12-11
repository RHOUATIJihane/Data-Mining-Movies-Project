"""Join TMDB, The Numbers and Rotten Tomatoes into one master table.

Two movies match when their normalized titles are similar enough and their years are equal.
The matching is one-to-one: a row can never be matched twice, so no movie is duplicated.
The sources are joined one after the other, (TMDB outer Numbers) outer Rotten, so every
movie of every source ends up in exactly one row of the master table.
"""

import numpy as np
import pandas as pd
from rapidfuzz import process
from rapidfuzz.distance import Levenshtein

from movies_pipeline.transform import normalize_title

DEFAULT_THRESHOLD = 100  # similarity in %, 100 = same normalized title

# Columns dropped from each source before the join.
DROP_COLUMNS = {
    "tmdb": ["genre_ids", "original_language"],
    "numbers": ["url"],
    "rotten": [
        "url",
        "release_date_streaming",
        "rerelease date (theaters)",
        "release date (streaming)",
        "box office (gross usa)",
        "release date (tv)",
        "release date (dvd)",
        "release_date_theaters_day",  # the month is kept for seasonality analysis
    ],
}


def prepare(df: pd.DataFrame, name: str, year_col: str | None = None) -> pd.DataFrame:
    """Normalize the title, standardize the year, drop junk columns, prefix every column."""
    df = df.copy()
    if year_col and year_col != "year":
        df = df.rename(columns={year_col: "year"})
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["title_normalized"] = df["title"].apply(normalize_title)
    df = df.drop(columns=DROP_COLUMNS.get(name, []), errors="ignore")
    # The index is reset so that row labels stay unique when the tables are joined.
    return df.add_prefix(f"{name}_").reset_index(drop=True)


def match_one_to_one(l_title, l_year, r_title, r_year, threshold=DEFAULT_THRESHOLD):
    """Return a table (left_idx, right_idx, score) of one-to-one matches.

    Only pairs with the same year and a similarity >= threshold are kept. Inside a year,
    the best scores are assigned first. Rows with an empty title or no year never match.
    """
    cutoff = threshold / 100

    l_valid = l_title.ne("") & l_year.notna()
    r_valid = r_title.ne("") & r_year.notna()
    l_groups = l_title[l_valid].groupby(l_year[l_valid]).groups
    r_groups = r_title[r_valid].groupby(r_year[r_valid]).groups

    rows = []
    for year, l_idx in l_groups.items():
        r_idx = r_groups.get(year)
        if r_idx is None:
            continue
        l_idx, r_idx = np.asarray(l_idx), np.asarray(r_idx)

        sims = process.cdist(
            l_title.loc[l_idx].tolist(),
            r_title.loc[r_idx].tolist(),
            scorer=Levenshtein.normalized_similarity,
            score_cutoff=cutoff,
            dtype=np.float32,
            workers=-1,
        )

        candidates = np.argwhere(sims >= cutoff)
        if len(candidates) == 0:
            continue
        scores = sims[candidates[:, 0], candidates[:, 1]]
        order = np.argsort(-scores, kind="stable")  # best score first, ties keep their order

        used_l, used_r = set(), set()
        for k in order:
            i, j = candidates[k]
            if i in used_l or j in used_r:
                continue
            used_l.add(i)
            used_r.add(j)
            rows.append((l_idx[i], r_idx[j], float(scores[k]) * 100))

    pairs = pd.DataFrame(rows, columns=["left_idx", "right_idx", "score"])
    return pairs.astype({"left_idx": "int64", "right_idx": "int64"})


def outer_join(
    left, right, l_title, l_year, r_title, r_year, score_col, threshold=DEFAULT_THRESHOLD
):
    """Fuzzy outer join: matched rows side by side, then the unmatched rows of both sides."""
    pairs = match_one_to_one(left[l_title], left[l_year], right[r_title], right[r_year], threshold)

    matched = pd.concat(
        [
            left.loc[pairs["left_idx"]].reset_index(drop=True),
            right.loc[pairs["right_idx"]].reset_index(drop=True),
        ],
        axis=1,
    )
    matched[score_col] = pairs["score"].round(2).values

    left_only = left.drop(index=pairs["left_idx"])
    right_only = right.drop(index=pairs["right_idx"])
    return pd.concat([matched, left_only, right_only], ignore_index=True)


def build_master(tmdb_df, numbers_df, rotten_df, threshold=DEFAULT_THRESHOLD) -> pd.DataFrame:
    """Return the master table, one row per movie, with the sources it was found in."""
    tmdb = prepare(tmdb_df, "tmdb", year_col="release_year")
    numbers = prepare(numbers_df, "numbers")
    rotten = prepare(rotten_df, "rotten", year_col="release_date_theaters_year")

    # Step 1: TMDB outer Numbers
    master = outer_join(
        tmdb,
        numbers,
        "tmdb_title_normalized",
        "tmdb_year",
        "numbers_title_normalized",
        "numbers_year",
        score_col="score_tmdb_numbers",
        threshold=threshold,
    )

    # Step 2 needs one title and one year per row: TMDB first, otherwise The Numbers.
    master["_key_title"] = master["tmdb_title_normalized"].combine_first(
        master["numbers_title_normalized"]
    )
    master["_key_year"] = master["tmdb_year"].combine_first(master["numbers_year"])

    # Step 2: (TMDB + Numbers) outer Rotten
    master = outer_join(
        master,
        rotten,
        "_key_title",
        "_key_year",
        "rotten_title_normalized",
        "rotten_year",
        score_col="score_master_rotten",
        threshold=threshold,
    )

    # One title, one year and one normalized title per movie, whichever source has them.
    master["title"] = (
        master["tmdb_title"]
        .combine_first(master["numbers_title"])
        .combine_first(master["rotten_title"])
    )
    master["year"] = (
        master["tmdb_year"]
        .combine_first(master["numbers_year"])
        .combine_first(master["rotten_year"])
    )
    master["title_normalized"] = master["_key_title"].combine_first(
        master["rotten_title_normalized"]
    )

    master["in_tmdb"] = master["tmdb_title"].notna()
    master["in_numbers"] = master["numbers_title"].notna()
    master["in_rotten"] = master["rotten_title"].notna()
    master["n_sources"] = master[["in_tmdb", "in_numbers", "in_rotten"]].sum(axis=1)

    master = master.drop(
        columns=[
            "_key_title",
            "_key_year",
            "tmdb_title_normalized",
            "numbers_title_normalized",
            "rotten_title_normalized",
            "tmdb_year",
            "numbers_year",
            "rotten_year",
        ],
        errors="ignore",
    )

    front = [
        "title",
        "year",
        "title_normalized",
        "in_tmdb",
        "in_numbers",
        "in_rotten",
        "n_sources",
        "score_tmdb_numbers",
        "score_master_rotten",
    ]
    rest = [c for c in master.columns if c not in front]
    master = master[front + rest]

    master = master.sort_values(["year", "title"]).reset_index(drop=True)
    master.insert(0, "master_id", master.index)

    # these next lines are copied from clean_msater.ipynb

    return master


def clean_master(master_df):
    columns_to_drop = [
        "master_id",
        "title_normalized",
        "score_tmdb_numbers",
        "score_master_rotten",
        "tmdb_tmdb_id",
        "tmdb_title",
        "tmdb_original_title",
        "numbers_title",
        "rotten_title",
    ]
    master_df.drop(columns=columns_to_drop, inplace=True)
    # removing the tmdb_ , numbers_ and rotten_ prefixes from the column names
    master_df.columns = master_df.columns.str.replace(r"^(tmdb_|numbers_|rotten_)", "", regex=True)

    return master_df


def all_candidate_pairs(df1, name1, df2, name2, threshold=DEFAULT_THRESHOLD) -> pd.DataFrame:
    """Every pair (same year, similarity >= threshold), not only the best one.

    df1 and df2 must come from prepare(). Used to look for ambiguous matches.
    """
    cutoff = threshold / 100
    t1, y1 = df1[f"{name1}_title_normalized"], df1[f"{name1}_year"]
    t2, y2 = df2[f"{name2}_title_normalized"], df2[f"{name2}_year"]

    v1 = t1.ne("") & y1.notna()
    v2 = t2.ne("") & y2.notna()
    g1 = t1[v1].groupby(y1[v1]).groups
    g2 = t2[v2].groupby(y2[v2]).groups

    rows = []
    for year, idx1 in g1.items():
        idx2 = g2.get(year)
        if idx2 is None:
            continue
        idx1, idx2 = np.asarray(idx1), np.asarray(idx2)
        sims = process.cdist(
            t1.loc[idx1].tolist(),
            t2.loc[idx2].tolist(),
            scorer=Levenshtein.normalized_similarity,
            score_cutoff=cutoff,
            dtype=np.float32,
            workers=-1,
        )
        for i, j in np.argwhere(sims >= cutoff):
            rows.append((idx1[i], idx2[j], year, float(sims[i, j]) * 100))

    pairs = pd.DataFrame(rows, columns=[f"{name1}_index", f"{name2}_index", "year", "similarity"])
    pairs.insert(1, f"{name1}_title", df1.loc[pairs[f"{name1}_index"], f"{name1}_title"].values)
    pairs.insert(3, f"{name2}_title", df2.loc[pairs[f"{name2}_index"], f"{name2}_title"].values)
    return pairs


def ambiguous_matches(df1, name1, df2, name2, threshold=DEFAULT_THRESHOLD) -> pd.DataFrame:
    """Pairs where a row of df1 matches several rows of df2, or the other way round."""
    pairs = all_candidate_pairs(df1, name1, df2, name2, threshold)
    i1, i2 = f"{name1}_index", f"{name2}_index"
    c1, c2 = f"n_{name2}_per_{name1}", f"n_{name1}_per_{name2}"
    pairs[c1] = pairs.groupby(i1)[i2].transform("nunique")
    pairs[c2] = pairs.groupby(i2)[i1].transform("nunique")

    ambiguous = pairs[(pairs[c1] > 1) | (pairs[c2] > 1)]
    return ambiguous.sort_values(["year", f"{name1}_title", f"{name2}_title"]).reset_index(
        drop=True
    )


def duplicate_keys(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """Rows of ONE source that share the same normalized title and the same year."""
    key = [f"{name}_title_normalized", f"{name}_year"]
    mask = df[f"{name}_title_normalized"].ne("") & df.duplicated(subset=key, keep=False)
    return df[mask].sort_values(key)
