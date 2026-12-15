"""The application of the project: the film indicators, a film explorer, and the data quality.

Run locally: streamlit run app/streamlit_app.py
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
# A copy of the repository may have the packages installed but not this project itself.
# Adding src/ to the search path makes the import below work in both cases.
sys.path.insert(0, str(ROOT / "src"))

from movies_pipeline import kpis  # noqa: E402
from movies_pipeline.monitoring import MAX_AGE_DAYS, freshness  # noqa: E402

TEAL, AMBER = "#0E7C86", "#F2A33A"  # the two colours of the charts
MASTER = ROOT / "data" / "master" / "merged_db.csv"

st.set_page_config(page_title="Movie data", page_icon=":material/movie:", layout="wide")


@st.cache_data(ttl=3600)  # read the file again at most once an hour
def load_master() -> pd.DataFrame:
    return pd.read_csv(MASTER)


master = load_master()

st.title("Movies: box office, critics and audience")
st.caption(
    "Sources: TMDB (film data), The Numbers (box office) and Rotten Tomatoes (scores). "
    "Course project."
)

fresh = freshness(master, now=datetime.now(UTC))
if fresh["last_release_date"] is None:
    st.error("The table has no valid release date.", icon=":material/error:")
else:
    message = (
        f"The most recent released film in the table dates from {fresh['last_release_date']}, "
        f"{fresh['age_days']} days ago."
    )
    if fresh["ok"]:
        st.success(message, icon=":material/check_circle:")
    else:
        st.error(
            f"{message} Older than {MAX_AGE_DAYS} days: the daily refresh may be broken.",
            icon=":material/error:",
        )

years = master["year"].dropna().astype(int)
first_year, last_year = int(years.min()), int(years.max())
year_range = st.slider("Release years", first_year, last_year, (first_year, last_year))
films = master[master["year"].between(*year_range)]

tab_kpis, tab_films, tab_data = st.tabs(["Indicators", "Films", "Data"])

# ----------------------------------------------------------------------------- Indicators
with tab_kpis:
    intl = kpis.international_share(films)
    gap = kpis.critic_audience_gap(films)
    indexed = kpis.seasonal_index(films)

    col1, col2, col3 = st.columns(3)
    col1.metric("Films in the selection", f"{len(films):,}", border=True)
    col2.metric(
        "Median international share",
        f"{intl['intl_share'].median():.0%}" if len(intl) else "n/a",
        help=f"Computed on {len(intl):,} films.",
        border=True,
    )
    col3.metric(
        "Mean critic-audience gap",
        f"{gap['gap'].mean():+.1f} points" if len(gap) else "n/a",
        help=f"Computed on {len(gap):,} films.",
        border=True,
    )

    left, right = st.columns(2)
    with left.container(border=True):
        st.subheader("International share of the box office, by year")
        st.caption(
            "Share of the worldwide box office earned outside the United States "
            "(median of the films of each year). Excluded: films not in The Numbers, "
            "missing or inconsistent amounts."
        )
        by_year = intl.assign(year=intl["year"].astype(int)).groupby("year")["intl_share"].median()
        st.line_chart(by_year, y_label="Share of worldwide box office", color=TEAL, height=320)
    with right.container(border=True):
        st.subheader("Critic score minus audience score")
        st.caption(
            "In points: positive when critics rated the film higher than the audience. "
            "Excluded: fewer than "
            f"{kpis.MIN_CRITIC_REVIEWS} critic reviews or {kpis.MIN_AUDIENCE_RATINGS} "
            "audience ratings."
        )
        bins = (
            pd.cut(gap["gap"], bins=range(-100, 101, 20), include_lowest=True)
            .value_counts()
            .sort_index()
        )
        bins.index = [round(interval.mid) for interval in bins.index]  # centre of each bin
        st.bar_chart(
            bins, x_label="Gap (points, centre of each 20-point bin)", y_label="Films", color=AMBER
        )

    with st.container(border=True):
        st.subheader("Does the release month matter?")
        st.caption(
            "Box office of each film divided by the median of its year (1.0 = typical film "
            "of that year), then the median per release month. Years with fewer than "
            f"{kpis.MIN_FILMS_PER_YEAR} films are left out."
        )
        monthly = kpis.index_by_month(indexed).set_index("release_date_theaters_month")
        st.bar_chart(
            monthly["median_index"],
            x_label="Release month (1 = January)",
            y_label="Median box office index",
            color=TEAL,
        )

# ----------------------------------------------------------------------------- Films
with tab_films:
    query = st.text_input("Search a title")
    shown = films[films["title"].str.contains(query, case=False, na=False, regex=False)]
    columns = [
        "title",
        "year",
        "worldwide_box_office",
        "critic_score_percentage",
        "audience_score_percentage",
        "vote_average",
        "n_sources",
    ]
    st.write(f"{len(shown):,} films.")
    st.dataframe(shown[columns].sort_values("worldwide_box_office", ascending=False))
    st.download_button(
        "Download this table",
        shown[columns].to_csv(index=False).encode("utf-8"),
        file_name="films.csv",
        mime="text/csv",
    )

# ----------------------------------------------------------------------------- Data
with tab_data:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Films in the table", f"{len(master):,}", border=True)
    col2.metric("In TMDB", f"{master['in_tmdb'].sum():,}", border=True)
    col3.metric("In The Numbers", f"{master['in_numbers'].sum():,}", border=True)
    col4.metric("In Rotten Tomatoes", f"{master['in_rotten'].sum():,}", border=True)
    st.subheader("Films found in 1, 2 or 3 sources")
    st.bar_chart(
        master["n_sources"].value_counts().sort_index(),
        x_label="Number of sources",
        y_label="Number of films",
        color=TEAL,
    )
    st.caption(
        "A film is present in a source when it was matched there by title and release year. "
        "Many films are in only one source: the sources do not cover the same films."
    )
