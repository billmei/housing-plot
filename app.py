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

import folium
import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from branca.colormap import LinearColormap
from folium.features import GeoJsonTooltip
from streamlit_folium import st_folium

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


def _ywr_colormap(vmax: float) -> LinearColormap:
    """RdYlGn ramp (0..vmax), sampled from matplotlib so the interactive map
    matches the static PNGs."""
    mpl = matplotlib.colormaps["RdYlGn"]
    colors = [matplotlib.colors.to_hex(mpl(i / 10)) for i in range(11)]
    cmap = LinearColormap(colors=colors, vmin=0, vmax=vmax)
    cmap.caption = "Youth-Woman Ratio (children <18 per working-age woman)"
    return cmap


def make_map(view: gpd.GeoDataFrame, vmax: float) -> folium.Map:
    """Interactive Leaflet choropleth: hover a tract to highlight it and read
    its name + stats."""
    cmap = _ywr_colormap(vmax)

    # Rounded copy for clean tooltips; keep only the columns we display.
    cols = ["tract_name", "county", "ywr", "home_age", "children_u18",
            "women_18_64", "geometry"]
    mview = view[cols].copy()
    mview["ywr"] = mview["ywr"].round(2)
    mview["home_age"] = mview["home_age"].round(0)

    def style(feat):
        y = feat["properties"]["ywr"]
        return {"fillColor": cmap(y) if y is not None else "#dddddd",
                "color": "white", "weight": 0.3, "fillOpacity": 0.82}

    def highlight(_feat):
        return {"weight": 2.5, "color": "#222222", "fillOpacity": 0.95}

    centroid = view.geometry.union_all().centroid
    m = folium.Map(location=[centroid.y, centroid.x], zoom_start=10,
                   tiles="cartodbpositron")
    folium.GeoJson(
        mview,
        style_function=style,
        highlight_function=highlight,
        tooltip=GeoJsonTooltip(
            fields=["tract_name", "county", "ywr", "home_age", "children_u18"],
            aliases=["Tract", "County", "YWR", "Avg home age (yrs)",
                     "Children &lt;18"],
            sticky=True,
        ),
    ).add_to(m)
    cmap.add_to(m)
    m.fit_bounds([[view.total_bounds[1], view.total_bounds[0]],
                  [view.total_bounds[3], view.total_bounds[2]]])
    return m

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
    if view.empty:
        st.info("Select at least one county to draw the map.")
    else:
        fig_map = make_map(view, vmax)
        # returned_objects=[] keeps hovering/panning from re-running the script.
        st_folium(fig_map, height=560, use_container_width=True,
                  returned_objects=[])
    st.caption("Green = more children per woman; orange/red = fewer. Hover a "
               "tract to highlight it and read its name. The urban core empties "
               "of children while suburbs stay family-heavy.")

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

# ----------------------------------------------------------------------------
# Data tables
# ----------------------------------------------------------------------------
st.subheader("Tract data")

table = (
    view.drop(columns="geometry")
    .loc[:, ["tract_name", "county", "ywr", "home_age", "children_u18",
             "women_18_64", "pop", "housing_units", "median_year_built",
             "avg_year_built", "GEOID"]]
    .sort_values("ywr", ascending=False, na_position="last")
    .reset_index(drop=True)
)

_col_config = {
    "tract_name": st.column_config.TextColumn("Tract"),
    "county": st.column_config.TextColumn("County"),
    "ywr": st.column_config.NumberColumn("YWR", format="%.2f"),
    "home_age": st.column_config.NumberColumn("Home age (yrs)", format="%.0f"),
    "children_u18": st.column_config.NumberColumn("Children <18", format="%d"),
    "women_18_64": st.column_config.NumberColumn("Women 18–64", format="%d"),
    "pop": st.column_config.NumberColumn("Population", format="%d"),
    "housing_units": st.column_config.NumberColumn("Housing units", format="%d"),
    "median_year_built": st.column_config.NumberColumn("Median yr built",
                                                       format="%d"),
    "avg_year_built": st.column_config.NumberColumn("Avg yr built", format="%.0f"),
    "GEOID": st.column_config.TextColumn("GEOID"),
}

st.markdown("**Top 10 tracts by Youth-Woman Ratio**")
st.dataframe(
    table.head(10).drop(columns=["women_18_64", "housing_units",
                                 "median_year_built", "avg_year_built", "GEOID"]),
    hide_index=True, use_container_width=True, column_config=_col_config,
)

st.markdown("**All tracts** — sorted by YWR; click any column header to re-sort.")
st.dataframe(
    table, hide_index=True, use_container_width=True, height=420,
    column_config=_col_config,
)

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
