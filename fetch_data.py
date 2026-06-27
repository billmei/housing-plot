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
**tracts** as the ~1 km^2 neighborhood unit:

  * Age/sex (ACS table B01001) and year-structure-built (B25034/B25035) come
    from the open `spatial-ucr` S3 bucket, which mirrors the Census ACS
    Summary File as per-table parquet files (geosnap project / UC Riverside).
    We use the 2021 vintage = ACS 2017-2021 5-year, the latest available there.
  * Tract geometry is the MassGIS 2020 census-tract release, mirrored on GitHub.

(The Census Bureau's own hosts, census.gov, are blocked by this environment's
network egress policy, so the S3 + GitHub mirrors stand in for them. Both serve
the identical public-domain Census data.)

DEFINITIONS (matching the article)
----------------------------------
  YWR        = (children under 18) / (working-age women, 18-64)
  home_age   = survey_year - median_year_structure_built  (years)

Run:  python fetch_data.py
Output: data/boston_tracts.geojson  (one row per tract, with YWR + home_age)
"""

from __future__ import annotations

import pathlib

import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq
import fsspec

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data"

# --- ACS vintage --------------------------------------------------------------
# 2021 == ACS 2017-2021 5-year estimates (latest on the spatial-ucr mirror).
ACS_YEAR = 2021

# --- Geography: Massachusetts portion of the Boston-Cambridge-Newton MSA ------
STATE_FIPS = "25"  # Massachusetts
BOSTON_METRO_COUNTIES = {
    "009": "Essex",
    "017": "Middlesex",
    "021": "Norfolk",
    "023": "Plymouth",
    "025": "Suffolk",
}

S3 = "https://spatial-ucr.s3.amazonaws.com/census/demographic_profile"
AGE_SEX_URL = f"{S3}/{ACS_YEAR}/acs_{ACS_YEAR}_X01_AGE_AND_SEX_tract.parquet"
HOUSING_URL = f"{S3}/{ACS_YEAR}/acs_{ACS_YEAR}_X25_HOUSING_CHARACTERISTICS_tract.parquet"

GEOMETRY_FILE = DATA / "ma_tracts_2020.geojson"
# MassGIS 2020 census tracts, mirrored on GitHub (the Census Bureau's own
# www2.census.gov host is blocked by some networks).
GEOMETRY_URL = ("https://raw.githubusercontent.com/carsonelmpicard/"
                "Massachussets-tracts/main/Tracts.geojson")

# B01001 "Sex by Age" cells we need (estimate columns) -------------------------
# Children under 18 = males under 18 + females under 18.
MALE_UNDER_18 = ["B01001_003E", "B01001_004E", "B01001_005E", "B01001_006E"]
FEMALE_UNDER_18 = ["B01001_027E", "B01001_028E", "B01001_029E", "B01001_030E"]
# Working-age women 18-64 = female cells 031..043.
WOMEN_18_64 = [f"B01001_{n:03d}E" for n in range(31, 44)]

MEDIAN_YEAR_BUILT = "B25035_001E"  # B25035: median year structure built

# B25034 "Year Structure Built" brackets (ACS 2017-2021). We compute each
# tract's *average* year built as a unit-weighted mean of bracket midpoints --
# this matches the article's "average age of a neighborhood's homes" and, unlike
# the mirror's B25035 median (suppressed to 0 for many tracts), is populated
# everywhere there is housing. The open bottom bracket ("1939 or earlier") is
# assigned a midpoint of 1925.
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


def _read_tract_columns(url: str, columns: list[str]) -> pd.DataFrame:
    """Read only `columns` (+ GEOID) for the parquet at `url` via HTTP range
    requests, then keep just Massachusetts tracts."""
    fh = fsspec.filesystem("https").open(url)
    table = pq.read_table(fh, columns=["GEOID", *columns])
    df = table.to_pandas().reset_index()  # GEOID is stored as the parquet index
    # GEOID on this mirror is the 11-digit tract code, sometimes with a
    # "14000US" summary-level prefix. Normalise to the bare 11 digits.
    df["GEOID"] = df["GEOID"].astype(str).str.replace("14000US", "", regex=False)
    df = df[df["GEOID"].str.startswith(STATE_FIPS)].copy()
    return df


def main() -> None:
    print(f"Reading age/sex (B01001) for {ACS_YEAR} ...")
    age = _read_tract_columns(AGE_SEX_URL, MALE_UNDER_18 + FEMALE_UNDER_18 + WOMEN_18_64)
    age["children_u18"] = age[MALE_UNDER_18 + FEMALE_UNDER_18].sum(axis=1)
    age["women_18_64"] = age[WOMEN_18_64].sum(axis=1)
    age = age[["GEOID", "children_u18", "women_18_64"]]

    print("Reading housing year-built (B25034 brackets + B25035 median) ...")
    brackets = list(YEAR_BUILT_BRACKETS)
    house = _read_tract_columns(HOUSING_URL, [MEDIAN_YEAR_BUILT, "B25034_001E", *brackets])
    house = house.rename(columns={MEDIAN_YEAR_BUILT: "median_year_built"})
    # Unit-weighted mean year built from the bracket midpoints.
    weighted = sum(house[col] * mid for col, mid in YEAR_BUILT_BRACKETS.items())
    total_units = house["B25034_001E"]
    house["avg_year_built"] = (weighted / total_units).where(total_units > 0)
    house = house[["GEOID", "median_year_built", "avg_year_built"]]

    df = age.merge(house, on="GEOID", how="inner")

    if not GEOMETRY_FILE.exists():
        print("Downloading tract geometry (MassGIS 2020) ...")
        DATA.mkdir(exist_ok=True)
        fsspec.filesystem("https").get_file(GEOMETRY_URL, str(GEOMETRY_FILE))

    print("Loading tract geometry (MassGIS 2020) ...")
    gdf = gpd.read_file(GEOMETRY_FILE)
    gdf["GEOID"] = gdf["GEOID20"].astype(str)
    gdf["county_fips"] = gdf["GEOID"].str[2:5]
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
        "GEOID", "county", "NAMELSAD20",
        "children_u18", "women_18_64", "ywr",
        "median_year_built", "avg_year_built", "home_age",
        "POP20", "HOUSING20", "geometry",
    ]
    gdf = gdf[keep].rename(columns={"NAMELSAD20": "tract_name", "POP20": "pop",
                                    "HOUSING20": "housing_units"})

    out = DATA / "boston_tracts.geojson"
    gdf.to_file(out, driver="GeoJSON")

    n = len(gdf)
    valid_ywr = gdf["ywr"].notna().sum()
    print(f"\nWrote {out}  ({n} tracts, {valid_ywr} with a valid YWR)")
    print(gdf[["ywr", "home_age"]].describe().round(2).to_string())


if __name__ == "__main__":
    main()
