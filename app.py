"""Streamlit app: reproduce the IFStudies "Where Have All the Families Gone?"
figures for the Boston metro area.

Run:  streamlit run app.py

Reads the processed tract dataset at data/boston_tracts.geojson (built by
fetch_data.py). The two views mirror the article:

  * a choropleth of the Youth-to-Woman Ratio (YWR) by census tract, and
  * YWR vs. the average age of a neighborhood's homes (the "lifecycle hump").
"""

from __future__ import annotations

import pathlib

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data" / "boston_tracts.geojson"

st.set_page_config(page_title="Boston: Where Have All the Families Gone?",
                   layout="wide")


@st.cache_data
def load_data() -> gpd.GeoDataFrame:
    gdf = gpd.read_file(DATA)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    return gdf.to_crs("EPSG:4326")


gdf = load_data()
# Projected copy (MA State Plane, meters) for correctly-shaped maps.
gdf_proj = gdf.to_crs("EPSG:26986")


def make_map(view_proj: gpd.GeoDataFrame, vmax: float):
    """Article-style YWR choropleth via matplotlib (renders offline -- no map
    tile / CDN dependency)."""
    fig, ax = plt.subplots(figsize=(7.5, 7.5))
    fig.patch.set_facecolor("#fbfbf3")
    ax.set_facecolor("#dbe9f0")
    has = view_proj.dropna(subset=["ywr"])
    has.plot(column="ywr", cmap="RdYlGn", vmin=0, vmax=vmax, linewidth=0.05,
             edgecolor="white", ax=ax)
    view_proj[view_proj["ywr"].isna()].plot(ax=ax, color="#eeeeee",
                                             linewidth=0.05, edgecolor="white")
    ax.set_axis_off()
    sm = plt.cm.ScalarMappable(cmap="RdYlGn", norm=plt.Normalize(0, vmax))
    cbar = fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.6,
                        pad=0.01, aspect=30)
    cbar.set_label("Youth-Woman Ratio")
    fig.tight_layout()
    return fig

st.title("Where Have All the Families Gone? — Boston Metro")
st.caption(
    "Reproduction of the two figures from Colin Williams' Institute for Family "
    "Studies essay, using public Census data. **Youth-to-Woman Ratio (YWR)** = "
    "children under 18 per working-age woman (18–64). Neighborhood = census "
    "tract. Data: ACS 2019–2023 (table B01001 for age/sex, B25034 for year "
    "built); tract geometry from census.gov TIGER 2023."
)

# ----------------------------------------------------------------------------
# Sidebar controls
# ----------------------------------------------------------------------------
st.sidebar.header("Controls")
counties = sorted(gdf["county"].dropna().unique())
chosen = st.sidebar.multiselect("Counties", counties, default=counties)
vmax = st.sidebar.slider("Color scale max (YWR)", 0.5, 1.5, 1.0, 0.05)
bin_width = st.sidebar.slider("Home-age bin width (years)", 2, 10, 5, 1)
min_tracts = st.sidebar.slider("Min tracts per bin (for the curve)", 1, 15, 5, 1)

view = gdf[gdf["county"].isin(chosen)].copy()
mapped = view.dropna(subset=["ywr"]).copy()

# ----------------------------------------------------------------------------
# Summary metrics
# ----------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Tracts shown", f"{len(mapped):,}")
c2.metric("Median YWR", f"{mapped['ywr'].median():.2f}")
c3.metric("Children under 18", f"{int(view['children_u18'].sum()):,}")
c4.metric("Median home age", f"{view['home_age'].median():.0f} yrs")

left, right = st.columns([1.05, 1])

# ----------------------------------------------------------------------------
# Map
# ----------------------------------------------------------------------------
with left:
    st.subheader("Youth-to-Woman Ratio by neighborhood")
    fig_map = make_map(gdf_proj[gdf_proj["county"].isin(chosen)], vmax)
    st.pyplot(fig_map)
    st.caption("Green = more children per woman; orange/red = fewer. The urban "
               "core empties of children while suburbs stay family-heavy.")

# ----------------------------------------------------------------------------
# YWR vs home age
# ----------------------------------------------------------------------------
with right:
    st.subheader("YWR vs. age of the housing stock")
    d = view[["ywr", "home_age", "pop"]].dropna()
    d = d[d["pop"] > 0]

    bins = np.arange(0, d["home_age"].max() + bin_width, bin_width)
    d = d.assign(bin=pd.cut(d["home_age"], bins))
    grouped = d.groupby("bin", observed=True)
    size = grouped.size()
    wmean = grouped.apply(lambda g: np.average(g["ywr"], weights=g["pop"]))
    curve = pd.DataFrame({
        "home_age": [iv.mid for iv in wmean.index],
        "ywr": wmean.values,
        "n": size.values,
    })
    curve = curve[curve["n"] >= min_tracts]

    fig_sc = px.scatter(
        d, x="home_age", y="ywr", size="pop", size_max=14, opacity=0.18,
        color_discrete_sequence=["#4a90a4"],
        labels={"home_age": "Average age of a neighborhood's homes (years)",
                "ywr": "Youth-Woman Ratio"},
    )
    fig_sc.add_scatter(x=curve["home_age"], y=curve["ywr"], mode="lines+markers",
                       line=dict(color="#b5651d", width=3),
                       marker=dict(size=7), name="Population-weighted mean")
    fig_sc.update_yaxes(range=[0, min(1.3, float(d["ywr"].quantile(0.995)))])
    fig_sc.update_layout(height=620, margin=dict(l=0, r=0, t=10, b=0),
                         legend=dict(yanchor="top", y=0.98, xanchor="right",
                                     x=0.98))
    st.plotly_chart(fig_sc, width="stretch")
    st.caption("The lifecycle 'hump': neighborhoods built ~40–55 years ago "
               "(1960s–70s) are the most child-dense; the newest downtown "
               "housing and the very oldest urban cores have far fewer kids.")

with st.expander("Notes, definitions, and data provenance"):
    st.markdown(
        """
**What this reproduces.** The original essay combines the Census Bureau's
*Gridded Environmental Impact Frame* with *CoreLogic* parcel records — both
restricted/proprietary. This app reproduces the same two concepts from public
data, using census tracts as the ~1 km² neighborhood unit.

**Metrics.**
- *Youth-to-Woman Ratio (YWR)* = children under 18 ÷ working-age women (18–64),
  from ACS table **B01001** (sex by age).
- *Average home age* = survey year − unit-weighted mean year built, from the
  **B25034** "year structure built" brackets (bracket midpoints; the
  open "1939 or earlier" bracket is assigned 1925).

**Sources.** ACS 2019–2023 5-year estimates from the live Census Data API
(api.census.gov); tract geometry from the Census Bureau's 2023 cartographic
boundary file (census.gov TIGER/GENZ2023). Geography: the Massachusetts
counties of the Boston-Cambridge-Newton metro (Suffolk, Middlesex, Norfolk,
Essex, Plymouth).

**Caveats.** Tracts are coarser than the article's 1 km² grid; the YWR is a
migration-and-fertility composite, not a pure birth rate; and this is the
latest single time point, not the 2000→2020 change the essay also studies.
        """
    )
