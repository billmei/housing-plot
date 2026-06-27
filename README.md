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
