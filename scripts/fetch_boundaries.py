"""Download municipal / precinct boundaries, Census county subdivisions,
Gazetteer land areas, and OMB metro (CBSA/NECTA) delineation files, then build
the canonical municipality crosswalk ``data/reference/ma_municipalities.csv``
and a municipal GeoJSON.

Run:  uv run python scripts/fetch_boundaries.py
"""
from __future__ import annotations

import zipfile

import geopandas as gpd
import pandas as pd

from common import PROCESSED, RAW, REFERENCE, download, norm_town, write_table

MASSGIS = "https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/state/"
TIGER = "https://www2.census.gov/geo/tiger/"
GAZ = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
DELIN = "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/"

FILES = {
    # MassGIS (authoritative municipal & precinct boundaries)
    "massgis/townssurvey_shp.zip": MASSGIS + "townssurvey_shp.zip",
    "massgis/wardsprecincts2022_poly.zip": MASSGIS + "wardsprecincts2022_poly.zip",
    "massgis/wardsprecincts_poly_2012.zip": MASSGIS + "wardsprecincts_poly.zip",
    # Census TIGER/Line county subdivisions (MA cities & towns) and counties
    "census_tiger/tl_2020_25_cousub.zip": TIGER + "TIGER2020/COUSUB/tl_2020_25_cousub.zip",
    "census_tiger/tl_2024_25_cousub.zip": TIGER + "TIGER2024/COUSUB/tl_2024_25_cousub.zip",
    "census_tiger/tl_2010_25_cousub10.zip": TIGER + "TIGER2010/COUSUB/2010/tl_2010_25_cousub10.zip",
    "census_tiger/tl_2020_25_vtd20.zip": TIGER + "TIGER2020PL/LAYER/VTD/2020/tl_2020_25_vtd20.zip",
    # Gazetteer (land / water area for density)
    "census_gazetteer/2020_gaz_cousubs_25.txt": GAZ + "2020_Gazetteer/2020_gaz_cousubs_25.txt",
    "census_gazetteer/2024_gaz_cousubs_25.txt": GAZ + "2024_Gazetteer/2024_gaz_cousubs_25.txt",
    "census_gazetteer/2010_Gaz_cousubs_national.zip": GAZ + "Gaz_cousubs_national.zip",
    # OMB delineations: CBSA/CSA (county based) and NECTA (town based, New England)
    "omb_delineations/list1_2023.xlsx": DELIN + "2023/delineation-files/list1_2023.xlsx",
    "omb_delineations/list2_2023.xlsx": DELIN + "2023/delineation-files/list2_2023.xlsx",
    "omb_delineations/list1_2020.xls": DELIN + "2020/delineation-files/list1_2020.xls",
    "omb_delineations/list2_2020.xls": DELIN + "2020/delineation-files/list2_2020.xls",
    "omb_delineations/list1_2013.xls": DELIN + "2013/delineation-files/list1.xls",
    # NOTE: list3/list4 (NECTA) spreadsheets are rejected by the census.gov WAF
    # ("Request Rejected"); NECTA membership is taken from TIGER NECTA polygons.
    "census_tiger/tl_2020_us_necta.zip": TIGER + "TIGER2020/NECTA/tl_2020_us_necta.zip",
    "census_tiger/tl_2020_us_nectadiv.zip": TIGER + "TIGER2020/NECTADIV/tl_2020_us_nectadiv.zip",
    "census_tiger/tl_2020_us_cnecta.zip": TIGER + "TIGER2020/CNECTA/tl_2020_us_cnecta.zip",
    "census_tiger/tl_2013_us_necta.zip": TIGER + "TIGER2013/NECTA/tl_2013_us_necta.zip",
}

COUNTY_NAMES = {
    "001": "Barnstable", "003": "Berkshire", "005": "Bristol", "007": "Dukes",
    "009": "Essex", "011": "Franklin", "013": "Hampden", "015": "Hampshire",
    "017": "Middlesex", "019": "Nantucket", "021": "Norfolk", "023": "Plymouth",
    "025": "Suffolk", "027": "Worcester",
}


def fetch():
    out = {}
    for rel, url in FILES.items():
        src = rel.split("/")[0]
        out[rel] = download(url, RAW / "boundaries" / rel, f"boundaries/{src}", min_bytes=500)
    return out


def read_zip(path, member_suffix=".shp"):
    with zipfile.ZipFile(path) as z:
        shp = [n for n in z.namelist() if n.lower().endswith(member_suffix)]
    return gpd.read_file(f"zip://{path}!{shp[0]}")


def build_crosswalk():
    towns = read_zip(RAW / "boundaries/massgis/townssurvey_shp.zip")
    # keep polygon layer (TOWNSSURVEY_POLYM = multipart, one row per town)
    with zipfile.ZipFile(RAW / "boundaries/massgis/townssurvey_shp.zip") as z:
        names = z.namelist()
    polym = [n for n in names if n.upper().endswith("POLYM.SHP")]
    if polym:
        towns = gpd.read_file(f"zip://{RAW / 'boundaries/massgis/townssurvey_shp.zip'}!{polym[0]}")
    towns = towns.rename(columns={c: c.upper() for c in towns.columns if c != "geometry"})
    t = towns.copy()
    t["town_id"] = t["TOWN_ID"].astype(int)
    t["town_name"] = t["TOWN"].str.title()
    t["_k"] = t["TOWN"].map(norm_town)

    cs = read_zip(RAW / "boundaries/census_tiger/tl_2020_25_cousub.zip")
    cs = cs[cs["COUSUBFP"] != "00000"]
    cs["_k"] = cs["NAME"].map(norm_town)
    cs = cs[["_k", "GEOID", "COUNTYFP", "COUSUBFP", "NAMELSAD", "CLASSFP", "ALAND", "AWATER"]]

    x = t.merge(cs, on="_k", how="left", validate="1:1")
    miss = x[x["GEOID"].isna()]["TOWN"].tolist()
    if miss:
        raise SystemExit(f"Unmatched towns vs TIGER cousub: {miss}")

    gaz = pd.read_csv(RAW / "boundaries/census_gazetteer/2020_gaz_cousubs_25.txt", sep="\t", dtype={"GEOID": str})
    gaz.columns = [c.strip() for c in gaz.columns]

    xw = pd.DataFrame({
        "town_id": x["town_id"],
        "town_name": x["town_name"],
        "town_name_upper": x["TOWN"],
        "cousub_geoid": x["GEOID"],
        "cousub_fips": x["COUSUBFP"],
        "county_fips": "25" + x["COUNTYFP"],
        "county_name": x["COUNTYFP"].map(COUNTY_NAMES),
        "census_name_lsad": x["NAMELSAD"],
        "massgis_type": x.get("TYPE"),
        "aland_sqm_2020": x["ALAND"],
        "awater_sqm_2020": x["AWATER"],
    }).merge(gaz[["GEOID", "ALAND_SQMI", "AWATER_SQMI", "INTPTLAT", "INTPTLONG"]]
             .rename(columns={"GEOID": "cousub_geoid", "ALAND_SQMI": "aland_sqmi_2020",
                              "AWATER_SQMI": "awater_sqmi_2020", "INTPTLAT": "lat", "INTPTLONG": "lon"}),
             on="cousub_geoid", how="left")

    # NECTA membership (2020 = last NECTA vintage; 2013 for comparison) by
    # town interior point within TIGER NECTA polygons (NECTAs are built from whole towns)
    pts = gpd.GeoDataFrame(xw[["cousub_geoid"]], geometry=gpd.points_from_xy(xw["lon"], xw["lat"]), crs=4269)
    for rel, pre, cols in [
        ("tl_2020_us_necta.zip", "necta_2020", ["NECTAFP", "NAME", "LSAD"]),
        ("tl_2020_us_nectadiv.zip", "nectadiv_2020", ["NCTADVFP", "NAME"]),
        ("tl_2020_us_cnecta.zip", "cnecta_2020", ["CNECTAFP", "NAME"]),
        ("tl_2013_us_necta.zip", "necta_2013", ["NECTAFP", "NAME", "LSAD"]),
    ]:
        try:
            poly = read_zip(RAW / "boundaries/census_tiger" / rel).to_crs(4269)
            poly = poly.rename(columns={c: c.rstrip("0123456789") if c[-2:] in ("10", "20") else c for c in poly.columns})
            j = gpd.sjoin(pts, poly[cols + ["geometry"]], how="left", predicate="within")
            j = j.drop_duplicates("cousub_geoid")
            ren = {cols[0]: f"{pre}_code", "NAME": f"{pre}_title"}
            if "LSAD" in cols:
                ren["LSAD"] = f"{pre}_lsad"  # M1 = metropolitan NECTA, M2 = micropolitan
            xw = xw.merge(pd.DataFrame(j[["cousub_geoid"] + cols]).rename(columns=ren), on="cousub_geoid", how="left")
        except Exception as e:
            print(f"NECTA join {rel} failed:", e)
    try:
        c = pd.read_excel(RAW / "boundaries/omb_delineations/list1_2023.xlsx", header=2, dtype=str)
        c = c[c["FIPS State Code"] == "25"]
        c["county_fips"] = c["FIPS State Code"] + c["FIPS County Code"]
        keep = {"county_fips": "county_fips", "CBSA Code": "cbsa_code_2023", "CBSA Title": "cbsa_title_2023",
                "Metropolitan/Micropolitan Statistical Area": "cbsa_type_2023",
                "Metropolitan Division Code": "metdiv_code_2023", "Metropolitan Division Title": "metdiv_title_2023",
                "CSA Code": "csa_code_2023", "CSA Title": "csa_title_2023",
                "Central/Outlying County": "central_outlying_2023"}
        c = c[[k for k in keep if k in c.columns]].rename(columns=keep)
        xw = xw.merge(c, on="county_fips", how="left")
    except Exception as e:
        print("CBSA parse failed:", e)

    xw = xw.sort_values("town_id")
    assert len(xw) == 351 and xw["town_id"].is_unique and xw["cousub_geoid"].is_unique
    REFERENCE.mkdir(parents=True, exist_ok=True)
    xw.to_csv(REFERENCE / "ma_municipalities.csv", index=False)

    # GeoJSON (WGS84) of municipalities with crosswalk attributes
    g = x[["town_id", "geometry"]].merge(xw, on="town_id")
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=towns.crs).to_crs(4326)
    (PROCESSED / "geography").mkdir(parents=True, exist_ok=True)
    g.to_file(PROCESSED / "geography/ma_municipalities.geojson", driver="GeoJSON")

    # Precincts (2022 MassGIS) GeoJSON
    for rel, out in [("massgis/wardsprecincts2022_poly.zip", "ma_precincts_2022.geojson"),
                     ("massgis/wardsprecincts_poly_2012.zip", "ma_precincts_2012.geojson")]:
        p = read_zip(RAW / "boundaries" / rel).to_crs(4326)
        p.to_file(PROCESSED / "geography" / out, driver="GeoJSON")
        print(out, len(p), list(p.columns))
    print("crosswalk rows:", len(xw))
    return xw


if __name__ == "__main__":
    fetch()
    build_crosswalk()
