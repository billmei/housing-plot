# Where Have All the Families Gone? — Boston Metro

A reproduction, for the **Boston metro area**, of the two figures in Colin
Williams' Institute for Family Studies essay
[*"Where Have All the Families Gone? Aging Empty Nesters and Housing Lock-In"*](https://ifstudies.org/blog/where-have-all-the-families-gone-aging-empty-nesters-and-housing-lock-in):

1. A choropleth of the **Youth-to-Woman Ratio (YWR)** by neighborhood.
2. **YWR vs. the average age of a neighborhood's homes** — the lifecycle "hump."

![map](outputs/ywr_map_boston.png)
![curve](outputs/ywr_vs_homeage_boston.png)

The urban core (downtown, Back Bay, the university belt) is orange/red — few
children per working-age woman — while the suburbs are green. Plotting YWR
against housing age reproduces the article's hump: child density peaks in
neighborhoods whose homes average ~45–55 years old (built in the 1960s–70s) and
falls off for both the newest downtown housing and the very oldest urban cores.

## What this is (and isn't)

The original essay combines two inputs that are **restricted/proprietary** and
cannot be downloaded: the Census Bureau's *Gridded Environmental Impact Frame*
(~1 km² population grid) and *CoreLogic* parcel records (home age/size). This
project reproduces the **same concepts from public data**, using **census
tracts** as the neighborhood unit.

| Article concept | Public proxy used here |
| --- | --- |
| Youth-to-Woman Ratio | children under 18 ÷ working-age women (18–64), ACS table **B01001** |
| Average age of homes | survey year − unit-weighted mean year built, ACS table **B25034** |
| ~1 km² grid cell | census tract |
| Single metro snapshot | the latest available vintage, **ACS 2017–2021 5-year** |

**Geography:** the Massachusetts counties of the Boston-Cambridge-Newton metro
— Suffolk, Middlesex, Norfolk, Essex, Plymouth (~1,000 tracts).

## Data sources

* **ACS 2017–2021** age/sex (B01001) and year-built (B25034/B25035) tables, read
  from the open [`spatial-ucr`](https://open.quiltdata.com/b/spatial-ucr) S3
  bucket, which mirrors the Census ACS Summary File as per-table parquet files
  (UC Riverside / the [geosnap](https://github.com/oturns/geosnap) project).
* **Tract geometry:** the MassGIS 2020 census-tract release, mirrored on GitHub
  ([carsonelmpicard/Massachussets-tracts](https://github.com/carsonelmpicard/Massachussets-tracts)).

These public mirrors are used in place of the Census Bureau's own `census.gov`
hosts (which were blocked by the build environment's network policy); both serve
the identical public-domain Census data.

## Layout

```
fetch_data.py   Build data/boston_tracts.geojson from the S3 ACS mirror + geometry
plots.py        Render the two static figures into outputs/
app.py          Interactive Streamlit version of both figures
data/boston_tracts.geojson   Processed, per-tract dataset (committed; app reads this)
```

## Run it

```bash
pip install -r requirements.txt

# (optional) rebuild the processed dataset from source
python fetch_data.py

# regenerate the static PNGs
python plots.py

# interactive app
streamlit run app.py
```

`data/boston_tracts.geojson` is committed, so `plots.py` and `app.py` work
without re-running `fetch_data.py`.

## Definitions & caveats

* **YWR** = children under 18 per working-age woman (18–64). It is a
  migration-and-fertility composite, *not* a pure birth rate — it captures where
  families *raise* children.
* **Average home age** uses B25034 year-built bracket midpoints (the open
  "1939 or earlier" bracket is assigned 1925), which is populated for nearly
  every tract; the ACS median-year-built field (B25035) is suppressed for many
  tracts on this mirror.
* Tracts are coarser than the article's 1 km² grid, and this shows a single
  time point rather than the 2000→2020 change the essay also analyzes.

---

# Appendix: Session context (resume with zero background)

This section is a handoff note so a brand-new session (or person) can continue
without any prior context. It records the goal, the decisions made, the
environment quirks discovered, and exactly how the data was obtained.

## Goal

Reproduce, for **Boston**, the plots in the IFStudies essay
*"Where Have All the Families Gone? Aging Empty Nesters and Housing Lock-In"*
(Colin Williams). The essay has three figures: (1) a YWR map of two metros,
(2) YWR vs. average home age (a "hump" curve, 2000 vs 2020), (3) % change in YWR
2000→2020 by home age.

## Decisions already made (by the user, mid-session)

* **Latest time point only** — no cross-time comparison. So figure (3), which
  needs two periods, was **dropped**. We build only the map + the YWR-vs-home-age
  curve, for one vintage.
* **Python + Streamlit** for the interactive viz.
* **Push directly to `main`, no pull requests.** (This overrides the default
  dev-branch workflow. The unused branch `claude/boston-family-housing-plots-vmolbx`
  was created by the harness but is not used.)
* Geography = **Massachusetts portion of the Boston-Cambridge-Newton MSA**
  (Suffolk, Middlesex, Norfolk, Essex, Plymouth). NH counties (Rockingham,
  Strafford) are in the MSA but were excluded (the MA geometry mirror is MA-only,
  and the MA core is recognizably "Boston").

## Environment constraints (IMPORTANT — these shaped every choice)

* **`census.gov` is hard-blocked** by the environment's network egress policy:
  `api.census.gov`, `www2.census.gov`, `data.census.gov`, `www.census.gov` all
  return 403 at the proxy, from **every** tool (curl, WebFetch, fsspec). Do not
  retry — it's an org policy denial. Diagnose with
  `curl -sS "$HTTPS_PROXY/__agentproxy/status"`.
* **Reachable hosts:** `github.com`, `raw.githubusercontent.com`,
  `api.github.com`, `codeload.github.com`, `media.githubusercontent.com`,
  `pypi.org`, `files.pythonhosted.org`, and **`*.amazonaws.com` (S3)**. Blocked:
  census.gov, censusreporter, data.cdc.gov, gist.githubusercontent.com.
* So the data comes from public **mirrors on S3 + GitHub** instead of census.gov.
  Same public-domain Census data.
* **GitHub MCP `get_file_contents` is scoped to `billmei/housing-plot` only.**
  To read other public repos, use plain `curl` to `raw.githubusercontent.com`
  (works) or the `api.github.com` trees API. MCP `search_code` /
  `search_repositories` work across all of GitHub.
* **Playwright**: Chromium is preinstalled but the pip `playwright` expects a
  different build. Launch with
  `executable_path="/opt/pw-browsers/chromium-1194/chrome-linux/chrome"`
  (check the exact dir — it may bump). Do NOT run `playwright install`.
* **Streamlit map rendering**: plotly's **geo** choropleth and **tile** maps
  (`px.choropleth`, `px.choropleth_map`, carto/mapbox styles) render **blank**
  here because they fetch topojson/tiles from `cdn.plot.ly` / carto CDNs, which
  are blocked. That's why the map in `app.py` is drawn with **matplotlib**
  (`st.pyplot`). Plotly **cartesian** charts (the scatter/curve) work fine —
  Streamlit bundles plotly.js locally.
* No R available. Packages are pip-installed (see `requirements.txt`). geopandas,
  pyarrow, fsspec, matplotlib, plotly, streamlit, playwright are all installed.

## Where the data actually comes from

Open S3 bucket **`spatial-ucr`** (UC Riverside / geosnap project), browseable
with the S3 REST API, e.g.:
`https://spatial-ucr.s3.amazonaws.com/?list-type=2&prefix=census/demographic_profile/`

The ACS Summary File is mirrored there as per-subject-table parquet, one file per
year per geography. We read **2021** (= ACS 2017–2021 5-year, the latest there),
**tract** level, via pyarrow + fsspec HTTP range requests (column projection —
no full download):

* `census/demographic_profile/2021/acs_2021_X01_AGE_AND_SEX_tract.parquet`
  — contains full **B01001** sex-by-age (`B01001_001E`…`B01001_049E`).
  GEOID is the parquet **index** (bare 11-digit), so `read_table(...).to_pandas().reset_index()`.
* `census/demographic_profile/2021/acs_2021_X25_HOUSING_CHARACTERISTICS_tract.parquet`
  — contains **B25034** year-built brackets (`_002E`..`_011E`) and **B25035_001E**
  median year built. Note: **B25035 is suppressed to 0 for ~300 metro tracts** on
  this mirror, so we compute average home age from the B25034 brackets instead.

Column → metric mapping (see `fetch_data.py` for the authoritative version):

* children under 18 = male `B01001_003E..006E` + female `B01001_027E..030E`
* working-age women 18–64 = female `B01001_031E..043E`
* **YWR** = children_u18 / women_18_64
* avg year built = unit-weighted mean of B25034 bracket midpoints
  (2020.5, 2014.5, 2004.5, 1994.5, 1984.5, 1974.5, 1964.5, 1954.5, 1944.5, **1925.0**
  for the open "1939 or earlier" bracket)
* **home_age** = 2021 − avg_year_built

Tract **geometry**: MassGIS 2020 release mirrored at
`https://raw.githubusercontent.com/carsonelmpicard/Massachussets-tracts/main/Tracts.geojson`
(25 MB; properties include `GEOID20`, `POP20`, `HOUSING20`). `fetch_data.py`
auto-downloads it if missing; it is gitignored (not committed).

> Other mirror that was inspected and rejected: the geosnap harmonized
> `census/acs/acs_2021_tract.parquet` has `n_persons_under_18` but **no**
> adult-women denominator and **no** housing-age variable — insufficient. The
> `demographic_profile` per-table parquets (above) are the right source.

## Current state — DONE

* `fetch_data.py` → `data/boston_tracts.geojson` (1028 tracts; YWR valid for
  1012, home_age for 1011). Committed.
* `plots.py` → `outputs/ywr_map_boston.png`, `outputs/ywr_vs_homeage_boston.png`.
  Committed. Both visually match the article (red urban core / green suburbs;
  hump peaking ~45–55-yr-old homes).
* `app.py` → Streamlit app, verified rendering via headless Chromium screenshot
  (no exceptions; matplotlib map + plotly curve both draw).
* Everything committed and pushed to **`main`**.

## Possible next steps (not yet done)

* Add the **NH portion** of the Boston MSA (need an NH tract geometry source;
  the current geojson is MA-only).
* If `census.gov` egress is ever allowed, switch `fetch_data.py` to the live
  Census API for a newer vintage (e.g. ACS 2019–2023) and exact B25035 medians.
* Optional: the article's 2000→2020 **change** figure (would need a second
  vintage, e.g. 2012 from the same S3 mirror, plus harmonizing tract boundaries).

## Reproduce from scratch

```bash
pip install -r requirements.txt
python fetch_data.py      # rebuilds data/boston_tracts.geojson from S3 + GitHub
python plots.py           # regenerates the two PNGs in outputs/
streamlit run app.py      # interactive app
```
