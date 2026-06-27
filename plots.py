"""Reproduce the two IFStudies figures for the Boston metro area.

Reads data/boston_tracts.geojson (built by fetch_data.py) and writes two PNGs
to outputs/:

  outputs/ywr_map_boston.png        -- choropleth of the Youth-to-Woman Ratio
  outputs/ywr_vs_homeage_boston.png -- YWR vs. average age of homes

Run: python plots.py
"""

from __future__ import annotations

import pathlib

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data"
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)

# Massachusetts State Plane (meters) -- correct local aspect ratio for the map.
MA_CRS = "EPSG:26986"
# Article uses a red-yellow-green diverging scale (orange = few kids, green =
# many) on a common 0..~1 scale.
CMAP = "RdYlGn"
YWR_VMIN, YWR_VMAX = 0.0, 1.0


def load() -> gpd.GeoDataFrame:
    gdf = gpd.read_file(DATA / "boston_tracts.geojson")
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    return gdf.to_crs(MA_CRS)


def make_map(gdf: gpd.GeoDataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 9))
    fig.patch.set_facecolor("#fbfbf3")
    ax.set_facecolor("#dbe9f0")  # water-colored background

    plot = gdf.dropna(subset=["ywr"])
    plot.plot(
        column="ywr",
        cmap=CMAP,
        vmin=YWR_VMIN,
        vmax=YWR_VMAX,
        linewidth=0.05,
        edgecolor="white",
        ax=ax,
    )
    # Tracts that are mostly group-quarters / no women still drawn faintly.
    gdf[gdf["ywr"].isna()].plot(ax=ax, color="#eeeeee", linewidth=0.05,
                                edgecolor="white")

    ax.set_axis_off()
    ax.set_title("Boston Metro Area", fontsize=18, fontweight="bold", pad=12)

    sm = plt.cm.ScalarMappable(cmap=CMAP,
                               norm=plt.Normalize(vmin=YWR_VMIN, vmax=YWR_VMAX))
    cbar = fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.6,
                        pad=0.02, aspect=30)
    cbar.set_label("Youth-Woman Ratio  (children <18 per working-age woman)",
                   fontsize=11)

    fig.text(0.5, 0.06,
             "Source: US Census Bureau ACS 2019-2023 (table B01001), "
             "tract geometry census.gov TIGER 2023",
             ha="center", fontsize=8, color="#666")
    fig.tight_layout()
    fig.savefig(OUT / "ywr_map_boston.png", dpi=200,
                bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    print("wrote outputs/ywr_map_boston.png")


def make_curve(gdf: gpd.GeoDataFrame) -> None:
    df = gdf[["ywr", "home_age", "pop"]].dropna()
    df = df[df["pop"] > 0]

    # Population-weighted mean YWR in 5-year home-age bins (the article pools
    # tracts and weights by population).
    bins = np.arange(0, df["home_age"].max() + 5, 5)
    df = df.assign(bin=pd.cut(df["home_age"], bins))

    def wmean(g):
        return np.average(g["ywr"], weights=g["pop"])

    grouped = df.groupby("bin", observed=True)
    # Only plot bins with enough tracts to be meaningful (trims noisy extremes).
    keep = grouped.size() >= 5
    curve = grouped.apply(wmean)[keep]
    centers = [iv.mid for iv in curve.index]

    fig, ax = plt.subplots(figsize=(9, 6))
    fig.patch.set_facecolor("#fbfbf3")
    ax.set_facecolor("#fbfbf3")

    # light scatter of tracts (size ~ population)
    ax.scatter(df["home_age"], df["ywr"], s=df["pop"] / 200,
               color="#4a90a4", alpha=0.18, edgecolor="none", zorder=1)
    # population-weighted binned curve
    ax.plot(centers, curve.values, color="#b5651d", lw=2.5, marker="o",
            ms=5, zorder=3, label="Population-weighted mean")

    ax.set_xlabel("Average age of a neighborhood's homes (years)", fontsize=12)
    ax.set_ylabel("Youth-Woman Ratio", fontsize=12)
    ax.set_title("Boston Metro: Youth-Woman Ratio by Age of Housing Stock\n"
                 "ACS 2019-2023, census tracts",
                 fontsize=14, fontweight="bold")
    ax.set_ylim(0, min(1.3, df["ywr"].quantile(0.995)))
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "ywr_vs_homeage_boston.png", dpi=200,
                facecolor=fig.get_facecolor())
    plt.close(fig)
    print("wrote outputs/ywr_vs_homeage_boston.png")


def main() -> None:
    gdf = load()
    make_map(gdf)
    make_curve(gdf)


if __name__ == "__main__":
    main()
