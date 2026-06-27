"""Build the Boston-metro tract dataset used to reproduce the IFStudies plots.

Reproduces, for the Boston metro area, the two figures in Colin Williams'
"Where Have All the Families Gone? Aging Empty Nesters and Housing Lock-In"
(Institute for Family Studies):

  1. A choropleth of the Youth-to-Woman Ratio (YWR) by neighborhood.
  2. YWR plotted against the average age of a neighborhood's homes.

DATA SOURCES
------------
The article uses two restricted/proprietary inputs that cannot be downloaded:
the Census Bureau's Gridded Environmental Impact Frame and CoreLogic parcel
records. We reproduce the *same concepts* from public data, using census
**tracts** as the ~1 km^2 neighborhood unit. Everything comes straight from
the U.S. Census Bureau's own servers (census.gov):

  * Age/sex (ACS table B01001) and year-structure-built (B25034/B25035) come
    from the live Census Data API (api.census.gov), ACS 2019-2023 5-year
    estimates -- the latest released vintage.
  * Tract geometry is the Census Bureau's 2023 cartographic boundary file
    (www2.census.gov, TIGER/GENZ2023), which uses 2020 census-tract
    boundaries -- the same vintage the ACS 5-year estimates are tabulated on.

The API requires a free key. Put it in a local `.env` file as
`CENSUS_API_KEY=...` (request one at https://api.census.gov/data/key_signup.html);
it is loaded with python-dotenv and never committed.

DEFINITIONS (matching the article)
----------------------------------
  YWR        = (children under 18) / (working-age women, 18-64)
  home_age   = survey_year - avg_year_structure_built  (years)

Run:  python fetch_data.py
Output: data/boston_tracts.geojson  (one row per tract, with YWR + home_age)
"""

from __future__ import annotations

import json
import os
import pathlib
import urllib.parse
import urllib.request

import geopandas as gpd
import pandas as pd
from dotenv import load_dotenv

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data"

# --- ACS vintage --------------------------------------------------------------
# 2023 == ACS 2019-2023 5-year estimates (the latest released vintage).
ACS_YEAR = 2023
API_BASE = f"https://api.census.gov/data/{ACS_YEAR}/acs/acs5"

# --- Geography: Massachusetts portion of the Boston-Cambridge-Newton MSA ------
STATE_FIPS = "25"  # Massachusetts
BOSTON_METRO_COUNTIES = {
    "009": "Essex",
    "017": "Middlesex",
    "021": "Norfolk",
    "023": "Plymouth",
    "025": "Suffolk",
}

# Census Bureau 2023 cartographic boundary file for Massachusetts tracts
# (2020 tract boundaries, 1:500k generalised). Pulled straight from census.gov.
GEOMETRY_FILE = DATA / "ma_tracts_2023.geojson"
GEOMETRY_URL = ("https://www2.census.gov/geo/tiger/GENZ2023/shp/"
                "cb_2023_25_tract_500k.zip")

# B01001 "Sex by Age" cells we need (estimate columns) -------------------------
TOTAL_POP = "B01001_001E"  # total population (used to size/weight the plots)
# Children under 18 = males under 18 + females under 18.
MALE_UNDER_18 = ["B01001_003E", "B01001_004E", "B01001_005E", "B01001_006E"]
FEMALE_UNDER_18 = ["B01001_027E", "B01001_028E", "B01001_029E", "B01001_030E"]
# Working-age women 18-64 = female cells 031..043.
WOMEN_18_64 = [f"B01001_{n:03d}E" for n in range(31, 44)]

MEDIAN_YEAR_BUILT = "B25035_001E"  # B25035: median year structure built
TOTAL_UNITS = "B25034_001E"        # B25034: total housing units (year-built universe)

# B25034 "Year Structure Built" brackets (ACS 2019-2023). We compute each
# tract's *average* year built as a unit-weighted mean of bracket midpoints --
# this matches the article's "average age of a neighborhood's homes". The open
# bottom bracket ("1939 or earlier") is assigned a midpoint of 1925.
YEAR_BUILT_BRACKETS = {
    "B25034_002E": 2020.5,  # Built 2020 or later
    "B25034_003E": 2014.5,  # 2010-2019
    "B25034_004E": 2004.5,  # 2000-2009
    "B25034_005E": 1994.5,  # 1990-1999
    "B25034_006E": 1984.5,  # 1980-1989
    "B25034_007E": 1974.5,  # 1970-1979
    "B25034_008E": 1964.5,  # 1960-1969
    "B25034_009E": 1954.5,  # 1950-1959
    "B25034_010E": 1944.5,  # 1940-1949
    "B25034_011E": 1925.0,  # 1939 or earlier (open-ended)
}


def _get_key() -> str:
    """Load the Census API key from the environment / a local .env file."""
    load_dotenv(HERE / ".env")
    key = os.environ.get("CENSUS_API_KEY", "").strip()
    if not key:
        raise SystemExit(
            "CENSUS_API_KEY is not set. Add it to a local .env file "
            "(CENSUS_API_KEY=...); request a free key at "
            "https://api.census.gov/data/key_signup.html"
        )
    return key


def _fetch_acs(variables: list[str], key: str) -> pd.DataFrame:
    """Fetch `variables` for every Massachusetts tract from the Census Data API.

    Returns a DataFrame indexed by the 11-digit tract GEOID. ACS annotates
    missing/suppressed cells with large negative "jam" values; those are
    coerced to NaN (none of our variables can legitimately be negative).
    """
    params = {
        "get": ",".join(variables),
        "for": "tract:*",
        "in": f"state:{STATE_FIPS}",
        "key": key,
    }
    url = f"{API_BASE}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=120) as resp:
        rows = json.load(resp)

    header, *data = rows
    df = pd.DataFrame(data, columns=header)
    df["GEOID"] = df["state"] + df["county"] + df["tract"]

    for col in variables:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        df.loc[df[col] < 0, col] = pd.NA  # negative = ACS jam/suppression value
    return df.set_index("GEOID")[variables]


def main() -> None:
    key = _get_key()

    print(f"Fetching ACS {ACS_YEAR} 5-year age/sex (B01001) from api.census.gov ...")
    age_vars = [TOTAL_POP, *MALE_UNDER_18, *FEMALE_UNDER_18, *WOMEN_18_64]
    age = _fetch_acs(age_vars, key)
    age["pop"] = age[TOTAL_POP]
    age["children_u18"] = age[MALE_UNDER_18 + FEMALE_UNDER_18].sum(axis=1)
    age["women_18_64"] = age[WOMEN_18_64].sum(axis=1)
    age = age[["pop", "children_u18", "women_18_64"]]

    print(f"Fetching ACS {ACS_YEAR} 5-year housing year-built (B25034/B25035) ...")
    house_vars = [MEDIAN_YEAR_BUILT, TOTAL_UNITS, *YEAR_BUILT_BRACKETS]
    house = _fetch_acs(house_vars, key)
    house = house.rename(columns={MEDIAN_YEAR_BUILT: "median_year_built",
                                  TOTAL_UNITS: "housing_units"})
    # Unit-weighted mean year built from the bracket midpoints.
    weighted = sum(house[col] * mid for col, mid in YEAR_BUILT_BRACKETS.items())
    house["avg_year_built"] = (weighted / house["housing_units"]).where(
        house["housing_units"] > 0)
    house = house[["housing_units", "median_year_built", "avg_year_built"]]

    df = age.join(house, how="outer")

    if not GEOMETRY_FILE.exists():
        print("Downloading tract geometry (census.gov GENZ2023) ...")
        DATA.mkdir(exist_ok=True)
        geo = gpd.read_file(GEOMETRY_URL)
        geo.to_file(GEOMETRY_FILE, driver="GeoJSON")

    print("Loading tract geometry (census.gov GENZ2023) ...")
    gdf = gpd.read_file(GEOMETRY_FILE)
    gdf["GEOID"] = gdf["GEOID"].astype(str)
    gdf["county_fips"] = gdf["COUNTYFP"].astype(str)
    gdf = gdf[gdf["county_fips"].isin(BOSTON_METRO_COUNTIES)].copy()
    gdf["county"] = gdf["county_fips"].map(BOSTON_METRO_COUNTIES)

    gdf = gdf.merge(df, on="GEOID", how="left")

    # --- Article metrics ------------------------------------------------------
    # Youth-to-Woman Ratio: children under 18 per working-age woman.
    gdf["ywr"] = gdf["children_u18"] / gdf["women_18_64"]
    # Average age of the neighborhood's homes, in years.
    gdf["home_age"] = ACS_YEAR - gdf["avg_year_built"]

    # Clean: drop tracts with no women (universities, etc.) or no homes.
    gdf.loc[gdf["women_18_64"] < 1, "ywr"] = pd.NA

    keep = [
        "GEOID", "county", "NAMELSAD",
        "pop", "children_u18", "women_18_64", "ywr",
        "housing_units", "median_year_built", "avg_year_built", "home_age",
        "geometry",
    ]
    gdf = gdf[keep].rename(columns={"NAMELSAD": "tract_name"})

    out = DATA / "boston_tracts.geojson"
    gdf.to_file(out, driver="GeoJSON")

    n = len(gdf)
    valid_ywr = gdf["ywr"].notna().sum()
    print(f"\nWrote {out}  ({n} tracts, {valid_ywr} with a valid YWR)")
    print(gdf[["ywr", "home_age"]].describe().round(2).to_string())


if __name__ == "__main__":
    main()
