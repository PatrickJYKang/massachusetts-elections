"""Voteview (Lewis et al.) members / DW-NOMINATE, roll-call votes and rollcall
metadata for Massachusetts members of the 106th-119th Congresses, plus Census
congressional-district boundaries and a municipality x district overlay.

Raw files      -> data/raw/voteview/{members,votes,rollcalls,parties,census_cd}/
Processed      -> data/processed/voteview/
Run:  uv run python scripts/fetch_voteview.py   (idempotent; skips existing raw)
"""
from __future__ import annotations

import gzip
import re
import shutil
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

from common import PROCESSED, RAW, download, load_towns, write_table

SRC = "voteview"
BASE = "https://voteview.com/static/data/out/"
CONGRESSES = range(106, 120)  # 106th (1999) .. 119th (2025-2027)
CHAMBERS = {"H": "House", "S": "Senate"}
RAWD = RAW / SRC
OUT = PROCESSED / SRC
GZIP_OVER = 200 * 1024 * 1024

# Census congressional-district boundaries (MA = state FIPS 25).
TIGER = "https://www2.census.gov/geo/tiger/"
CD_FILES = {
    # plan label: (local file, url, member (state filter needed?), congresses)
    "1992": ("cd25_106_shp.zip", TIGER + "PREVGENZ/cd/cd106shp/cd25_106_shp.zip", range(106, 108)),
    "2002": ("tl_2010_25_cd108.zip", TIGER + "TIGER2010/CD/108/tl_2010_25_cd108.zip", range(108, 113)),
    "2012": ("tl_2013_us_cd113.zip", TIGER + "TIGER2013/CD/tl_2013_us_cd113.zip", range(113, 118)),
    "2022": ("tl_2022_25_cd118.zip", TIGER + "TIGER2022/CD/tl_2022_25_cd118.zip", range(118, 120)),
    "2022_cd119": ("tl_2024_25_cd119.zip", TIGER + "TIGER2024/CD/tl_2024_25_cd119.zip", range(119, 120)),
}
SLIVER = 0.001  # minimum share of town area kept in the overlay
MA_ALBERS = "EPSG:26986"  # NAD83 / Massachusetts Mainland (metres)


def maybe_gzip(p: Path) -> Path:
    if p.exists() and p.stat().st_size > GZIP_OVER:
        gz = p.with_suffix(p.suffix + ".gz")
        with open(p, "rb") as fi, gzip.open(gz, "wb") as fo:
            shutil.copyfileobj(fi, fo)
        p.unlink()
        return gz
    return p


def get(kind: str, ch: str, c: int) -> Path | None:
    name = f"{ch}{c}_{kind}.csv"
    dest = RAWD / kind / name
    gz = dest.with_suffix(".csv.gz")
    if gz.exists():
        return gz
    p = download(BASE + f"{kind}/{name}", dest, SRC, min_bytes=100)
    return maybe_gzip(p) if p else None


def fetch_tables():
    members, votes, rolls, parties = [], [], [], []
    for c in CONGRESSES:
        for ch in CHAMBERS:
            m = pd.read_csv(get("members", ch, c))
            members.append(m)
            ma = m.loc[m["state_abbrev"] == "MA"]
            icpsr = set(ma["icpsr"])
            v = pd.read_csv(get("votes", ch, c))
            votes.append(v.loc[v["icpsr"].isin(icpsr)])
            rolls.append(pd.read_csv(get("rollcalls", ch, c), low_memory=False))
            pp = get("parties", ch, c)
            if pp:
                parties.append(pd.read_csv(pp))
            print(c, ch, len(ma), "MA members", len(votes[-1]), "MA votes")
    return (pd.concat(members), pd.concat(votes), pd.concat(rolls),
            pd.concat(parties) if parties else None)


def process(members, votes, rolls, parties):
    OUT.mkdir(parents=True, exist_ok=True)
    ma = members.loc[members["state_abbrev"] == "MA"].copy()
    ma["chamber"] = ma["chamber"].astype(str)
    ma = ma.sort_values(["congress", "chamber", "district_code", "icpsr"])
    write_table(ma, OUT / "ma_members")

    v = votes[["congress", "chamber", "rollnumber", "icpsr", "cast_code", "prob"]].copy()
    v["icpsr"] = v["icpsr"].astype("int64")
    v["chamber"] = v["chamber"].astype("string")
    v = v.sort_values(["congress", "chamber", "rollnumber", "icpsr"])
    v.to_parquet(OUT / "ma_member_votes.parquet", index=False)

    # Rollcalls on which at least one MA member was a member (all rollcalls of
    # the chamber/congress -- MA members are always present in both chambers).
    rolls = rolls.sort_values(["congress", "chamber", "rollnumber"])
    for col in rolls.columns:
        if rolls[col].dtype == object:
            rolls[col] = rolls[col].astype("string")
    rolls.to_parquet(OUT / "ma_rollcalls.parquet", index=False)

    if parties is not None:
        write_table(parties.sort_values(["congress", "chamber", "party_code"]),
                    OUT / "parties_106_119")

    # House member -> district per congress (for linking to district maps)
    h = ma.loc[ma["chamber"] == "House",
               ["congress", "icpsr", "bioname", "party_code", "district_code",
                "occupancy", "last_means", "bioguide_id"]].copy()
    plan = {c: p for p, (_, _, cs) in CD_FILES.items() if p != "2022_cd119" for c in cs}
    h["district_plan"] = h["congress"].map(plan)
    h["start_year"] = 1789 + 2 * (h["congress"] - 1)
    write_table(h, OUT / "ma_house_member_districts")
    return ma, v, rolls


def fetch_cd_overlay():
    towns = gpd.read_file(PROCESSED / "geography" / "ma_municipalities.geojson")
    towns = towns[["town_id", "town_name", "cousub_geoid", "geometry"]].to_crs(MA_ALBERS)
    towns["town_area_m2"] = towns.area
    rows, cds = [], []
    for plan, (fn, url, congs) in CD_FILES.items():
        p = download(url, RAWD / "census_cd" / fn, SRC, min_bytes=1000)
        if p is None:
            continue
        g = gpd.read_file(f"zip://{p}")
        st = next(c for c in g.columns if re.fullmatch(r"STATEFP\d*|ST", c.upper()))
        g = g.loc[g[st].astype(str).str.zfill(2) == "25"].copy()
        cdcol = next(c for c in g.columns if re.fullmatch(r"CD\d{3}FP|CD", c.upper()))
        g["district_code"] = pd.to_numeric(g[cdcol], errors="coerce").astype("Int64")
        if g.crs is None:  # 2000-era cartographic boundary file ships without .prj;
            g = g.set_crs("EPSG:4269")  # geographic NAD83 assumed (see docs)
        g = g.dissolve("district_code", as_index=False)[["district_code", "geometry"]]
        g = g.loc[g["district_code"].notna() & (g["district_code"] > 0)]
        g["plan"] = plan
        g["congresses"] = f"{min(congs)}-{max(congs)}"
        cds.append(g.to_crs("EPSG:4326"))
        gp = g.to_crs(MA_ALBERS)
        inter = gpd.overlay(towns, gp, how="intersection", keep_geom_type=True)
        inter["area_m2"] = inter.area
        inter = inter.loc[inter["area_m2"] > 1]
        inter["share_of_town_area"] = inter["area_m2"] / inter["town_area_m2"]
        inter["plan"] = plan
        inter["tiger_file"] = fn
        inter["congresses"] = f"{min(congs)}-{max(congs)}"
        rows.append(inter.drop(columns="geometry"))
    ov = pd.concat(rows, ignore_index=True)
    # Drop boundary-misalignment slivers (< 0.1 % of the town's area): TIGER and
    # MassGIS linework differ by metres, producing thousands of m^2 fragments.
    ov = ov.loc[ov["share_of_town_area"] >= SLIVER].copy()
    # share within (town, plan) re-normalised over covered area (coverage reported)
    ov["town_coverage"] = ov.groupby(["plan", "town_id"])["share_of_town_area"].transform("sum")
    ov["share_normalised"] = ov["share_of_town_area"] / ov["town_coverage"]
    ov["small_piece"] = ov["share_of_town_area"] < 0.01
    big = ov.loc[~ov["small_piece"]].groupby(["plan", "town_id"])["district_code"].nunique()
    ov["is_split_town"] = pd.MultiIndex.from_frame(ov[["plan", "town_id"]]).map(lambda k: big.get(k, 1) > 1)
    ov["is_primary_district"] = ov.groupby(["plan", "town_id"])["share_normalised"].transform("max") == ov["share_normalised"]
    ov = ov[["plan", "congresses", "tiger_file", "town_id", "town_name", "cousub_geoid", "district_code",
             "area_m2", "town_area_m2", "share_of_town_area", "town_coverage", "share_normalised",
             "small_piece", "is_split_town", "is_primary_district"]].sort_values(["plan", "town_id", "district_code"])
    write_table(ov, OUT / "ma_town_cd_overlay")
    allcd = pd.concat(cds, ignore_index=True)
    gpd.GeoDataFrame(allcd, crs="EPSG:4326").to_file(OUT / "ma_congressional_districts.geojson", driver="GeoJSON")
    miss = set(load_towns()["town_id"]) - set(ov["town_id"])
    print("overlay rows", len(ov), "towns missing:", miss)
    return ov


if __name__ == "__main__":
    t = fetch_tables()
    process(*t)
    fetch_cd_overlay()
