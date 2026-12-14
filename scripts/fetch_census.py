"""Acquire US Census Bureau data for Massachusetts municipalities (county
subdivisions), block groups and blocks, and build tidy processed tables.

Products
--------
* ACS 5-year detailed tables, every vintage 2009-2024, county subdivisions
  (+ block groups for the latest vintage).
* Decennial census 2000 (SF1, SF3), 2010 (SF1), 2020 (PL 94-171, DHC).
* Population Estimates Program sub-county totals (2000-2025).

Access note
-----------
As of 2026-12 the Census Data API (api.census.gov) refuses *data* requests
without an API key (HTTP 302 -> missing_key.html). Metadata endpoints
(``variables``/``groups`` JSON) still work without a key. This script therefore
reads the data from the official bulk summary files on www2.census.gov and uses
the API only for variable metadata (labels, concepts, universes). All files go
through ``common.download`` and are logged in ``data/raw/_manifest.csv``.

Run:  uv run python scripts/fetch_census.py   (idempotent; re-uses raw files)
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from common import PROCESSED, RAW, REFERENCE, download, load_towns, write_table

CRAW = RAW / "census"
OUT = PROCESSED / "census"
SRC = "census"
API = "https://api.census.gov/data"
WWW2 = "https://www2.census.gov"
ACS_SF = f"{WWW2}/programs-surveys/acs/summary_file"

ACS_VINTAGES = list(range(2009, 2025))          # 2005-2009 ... 2020-2024
ACS_LATEST = ACS_VINTAGES[-1]
ACS_TABLES = [
    "B01001", "B01002", "B01003",               # age / sex, median age, total pop
    "B03002",                                    # Hispanic origin by race
    "B05001", "B05002", "B05003",                # nativity & citizenship (B05003 by age)
    "B08301",                                    # means of transportation to work
    "B15002", "B15003",                          # educational attainment 25+
    "B17001",                                    # poverty status
    "B19013", "B19301",                          # median HH income, per-capita income
    "B23025",                                    # employment status
    "B25001", "B25003", "B25077",                # housing units, tenure, median value
    "B29001",                                    # citizen voting-age population
    "C24010", "C24030",                          # occupation, industry
]
ACS_FALLBACK = {"B23025": "B23001"}  # if a table is absent in a vintage, use this
# Sentinel / jam values used in ACS files -> NaN (code retained in long table)
SENTINEL_FLOOR = -100_000_000


def log(*a):
    print(*a, flush=True)


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def fetch(url: str, dest: Path, **kw) -> Path:
    p = download(url, dest, SRC, **kw)
    if p is None:
        raise RuntimeError(f"download failed: {url}")
    return p


def fetch_opt(url: str, dest: Path, **kw) -> Path | None:
    return download(url, dest, SRC, retries=2, **kw)


def to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.strip().replace({"": None, ".": None}), errors="coerce")


def clean_sentinel(v: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return (value with sentinels -> NaN, sentinel code or NaN)."""
    sent = v.where(v <= SENTINEL_FLOOR)
    return v.where(~(v <= SENTINEL_FLOOR)), sent


def api_meta(path: str, dest: Path) -> dict | None:
    p = fetch_opt(f"{API}/{path}", dest, min_bytes=50)
    if p is None:
        return None
    return json.loads(p.read_text())


def norm_label(lbl: str) -> list[str]:
    """'Estimate!!Total:!!Male:!!Under 5 years' -> ['male','under 5 years']
    (drops 'Estimate', the root 'Total' and trailing colons; lower case)."""
    parts = [x.strip().rstrip(":").rstrip("-").strip().lower() for x in str(lbl).split("!!")]
    parts = [x for x in parts if x and x not in ("estimate", "margin of error")]
    if parts and parts[0] in ("total", "median age"):
        parts = parts[1:]
    return parts


# ----------------------------------------------------------------------------
# ACS metadata (API, keyless)
# ----------------------------------------------------------------------------
def acs_tables(year: int) -> list[str]:
    d = CRAW / "api_metadata" / "acs5" / str(year)
    groups = api_meta(f"{year}/acs/acs5/groups.json", d / "groups.json")
    have = {g["name"] for g in groups["groups"]}
    tabs = [t for t in ACS_TABLES if t in have]
    tabs += [fb for t, fb in ACS_FALLBACK.items() if t not in have and fb in have]
    return tabs


def acs_metadata(year: int, tables: list[str]) -> pd.DataFrame:
    d = CRAW / "api_metadata" / "acs5" / str(year)
    rows = []
    for t in tables:
        g = api_meta(f"{year}/acs/acs5/groups/{t}.json", d / f"groups_{t}.json")
        if not g:
            continue
        for var, v in g["variables"].items():
            m = re.fullmatch(r"([BC]\d{5})_(\d{3})E", var)
            if not m:
                continue
            rows.append({"vintage": year, "table": t, "line": int(m.group(2)),
                         "variable": f"{t}_{m.group(2)}", "label": v.get("label", ""),
                         "concept": v.get("concept", ""), "universe": v.get("universe")})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# ACS sequence-based summary file (2009-2020)
# ----------------------------------------------------------------------------
def acs_seq_lookup(year: int) -> pd.DataFrame:
    d = CRAW / "acs5" / str(year)
    if year <= 2012:
        url = f"{ACS_SF}/{year}/documentation/5_year/user_tools/Sequence_Number_and_Table_Number_Lookup.txt"
    else:
        url = f"{ACS_SF}/{year}/documentation/user_tools/ACS_5yr_Seq_Table_Number_Lookup.txt"
    p = fetch(url, d / Path(url).name)
    lk = pd.read_csv(p, dtype=str, encoding="latin-1").iloc[:, :9]
    # header wording differs by vintage (e.g. 2011) -> rename by position
    lk.columns = ["File ID", "Table ID", "Sequence Number", "Line Number", "Start Position",
                  "Total Cells in Table", "Total Cells in Sequence", "Table Title", "Subject Area"]
    lk = lk.apply(lambda c: c.str.strip().replace({".": ""}))
    return lk


def acs_seq_layout(lk: pd.DataFrame, tables: list[str]) -> tuple[pd.DataFrame, dict]:
    """Return per-cell layout (table, line, seq, col) and universe text."""
    out, univ = [], {}
    for t in tables:
        sub = lk[lk["Table ID"].str.strip() == t]
        if sub.empty:
            continue
        u = sub[sub["Table Title"].fillna("").str.strip().str.startswith("Universe")]
        if len(u):
            univ[t] = re.sub(r"^Universe:\s*", "", u["Table Title"].iloc[0].strip())
        starts = sub[sub["Start Position"].fillna("").str.strip() != ""]
        start_by_seq = {int(r["Sequence Number"]): int(float(r["Start Position"])) for _, r in starts.iterrows()}
        ln = sub["Line Number"].fillna("").str.strip()
        cells = sub[ln.str.fullmatch(r"\d+")].copy()
        cells["line"] = cells["Line Number"].astype(int)
        cells["seq"] = cells["Sequence Number"].astype(int)
        for seq, grp in cells.groupby("seq"):
            grp = grp.sort_values("line")
            s0 = start_by_seq[seq]
            for i, line in enumerate(grp["line"]):
                out.append({"table": t, "line": line, "seq": seq, "col": s0 - 1 + i,
                            "lk_label": grp["Table Title"].iloc[i]})
    return pd.DataFrame(out), univ


def acs_seq_geo(year: int) -> pd.DataFrame:
    """LOGRECNO -> GEOID for MA county subdivisions (sumlev 060) + state."""
    d = CRAW / "acs5" / str(year)
    base = f"{ACS_SF}/{year}/data/5_year_seq_by_state/Massachusetts/All_Geographies_Not_Tracts_Block_Groups/"
    name = f"g{year}5ma.txt" if year == 2009 else f"g{year}5ma.csv"
    p = fetch(base + name, d / name)
    rows = []
    with open(p, encoding="latin-1", newline="") as f:
        it = f if year == 2009 else csv.reader(f)
        for line in it:
            if year == 2009:
                sumlev, comp, logrec = line[8:11], line[11:13], line[13:20]
                m = re.search(r"(\d{3})00US(\d+)", line)
                geoid = m.group(2) if m else ""
                nm = line[218:418].strip()
            else:
                rec = line
                sumlev, comp, logrec = rec[2], rec[3], rec[4]
                gi = [i for i, x in enumerate(rec) if re.fullmatch(r"\d{3}00US\d*", x)]
                geoid = rec[gi[0]].split("US")[1] if gi else ""
                nm = rec[gi[0] + 1] if gi else ""
            if comp == "00" and sumlev in ("040", "060"):
                rows.append({"sumlev": sumlev, "logrecno": int(logrec), "geoid": geoid, "name": nm})
    return pd.DataFrame(rows)


def acs_seq_read(year: int, tables: list[str]) -> tuple[pd.DataFrame, dict]:
    lk = acs_seq_lookup(year)
    lay, univ = acs_seq_layout(lk, tables)
    geo = acs_seq_geo(year)
    keep = set(geo["logrecno"])
    d = CRAW / "acs5" / str(year) / "seq"
    base = f"{ACS_SF}/{year}/data/5_year_seq_by_state/Massachusetts/All_Geographies_Not_Tracts_Block_Groups/"
    frames = []
    for seq, cells in lay.groupby("seq"):
        zname = f"{year}5ma{seq:04d}000.zip"
        zp = fetch(base + zname, d / zname)
        with zipfile.ZipFile(zp) as z:
            parts = {}
            for kind in ("e", "m"):
                nm = [n for n in z.namelist() if Path(n).name.lower() == f"{kind}{year}5ma{seq:04d}000.txt"][0]
                try:
                    raw = pd.read_csv(z.open(nm), header=None, dtype=str, encoding="latin-1")
                except pd.errors.EmptyDataError:  # sequence has no records here
                    log(f"  {year} seq {seq}: empty {kind}-file ({sorted(set(cells['table']))})")
                    break
                raw = raw[raw[5].astype(int).isin(keep)]
                cols = cells["col"].tolist()
                vals = raw[cols].copy()
                vals.columns = [f"{t}_{l:03d}" for t, l in zip(cells["table"], cells["line"])]
                vals.insert(0, "logrecno", raw[5].astype(int).values)
                parts[kind] = vals.melt(id_vars="logrecno", var_name="variable",
                                        value_name="estimate" if kind == "e" else "moe")
        if len(parts) == 2:
            frames.append(parts["e"].merge(parts["m"], on=["logrecno", "variable"], how="left"))
    long = pd.concat(frames, ignore_index=True).merge(geo, on="logrecno")
    long["estimate"] = to_num(long["estimate"])
    long["moe"] = to_num(long["moe"])
    return long.drop(columns="logrecno"), univ


# ----------------------------------------------------------------------------
# ACS table-based summary file (2021+)
# ----------------------------------------------------------------------------
def acs_tbl_read(year: int, tables: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Download each national table file, keep MA rows (state, cousub, block
    group), delete the national file to save disk. Returns long table."""
    d = CRAW / "acs5" / str(year) / "table_based"
    frames, missing = [], []
    for t in tables:
        fn = f"acsdt5y{year}-{t.lower()}.dat"
        ma = d / fn.replace(".dat", ".MA.dat")
        if not ma.exists():
            url = f"{ACS_SF}/{year}/table-based-SF/data/5YRData/{fn}"
            nat = fetch_opt(url, d / fn, min_bytes=1000)
            if nat is None:
                missing.append(t)
                continue
            with open(nat, encoding="latin-1") as fi, open(ma, "w") as fo:
                fo.write(fi.readline())
                for line in fi:
                    if line.startswith(("0400000US25|", "0600000US25", "1500000US25")):
                        fo.write(line)
            nat.unlink()  # national file (~20-230 MB) not kept; sha256 is in manifest
        df = pd.read_csv(ma, sep="|", dtype=str)
        long = df.melt(id_vars="GEO_ID", var_name="v", value_name="val")
        m = long["v"].str.extract(r"^([BC]\d{5})_([EM])(\d{3})$")
        long["variable"] = m[0] + "_" + m[2]
        long["kind"] = m[1]
        w = long.pivot_table(index=["GEO_ID", "variable"], columns="kind", values="val",
                             aggfunc="first").reset_index()
        frames.append(w.rename(columns={"E": "estimate", "M": "moe"}))
    out = pd.concat(frames, ignore_index=True)
    out["sumlev"] = out["GEO_ID"].str[:3]
    out["geoid"] = out["GEO_ID"].str.split("US").str[1]
    out["name"] = out["geoid"].map(tiger_cousub_names())  # table-based files carry no names
    out["estimate"] = to_num(out["estimate"])
    out["moe"] = to_num(out["moe"])
    return out.drop(columns="GEO_ID"), missing


def tiger_cousub_names() -> dict[str, str]:
    """GEOID -> NAMELSAD from the TIGER 2020 and 2024 MA county-subdivision
    files already downloaded by fetch_boundaries.py (2024 codes override)."""
    import pyogrio
    names = {}
    for f in ("tl_2020_25_cousub.zip", "tl_2024_25_cousub.zip"):
        p = RAW / "boundaries" / "census_tiger" / f
        if p.exists():
            d = pyogrio.read_dataframe(p, read_geometry=False, columns=["GEOID", "NAMELSAD"])
            names.update(dict(zip(d["GEOID"], d["NAMELSAD"])))
    return names


def acs_all() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Long ACS table for cousubs (all vintages) and block groups (latest)."""
    longs, metas, bg = [], [], None
    for y in ACS_VINTAGES:
        log(f"ACS 5-year {y}")
        tables = acs_tables(y)
        meta = acs_metadata(y, tables)
        if y <= 2020:
            long, univ = acs_seq_read(y, tables)
            meta["universe"] = meta["universe"].fillna(meta["table"].map(univ))
        else:
            long, missing = acs_tbl_read(y, tables)
            if missing:
                log(f"  table files missing for {y}: {missing}")
        long["vintage"] = y
        if y == ACS_LATEST:
            bg = long[long["sumlev"] == "150"].copy()
        longs.append(long[long["sumlev"].isin(["040", "060"])])
        metas.append(meta)
    return pd.concat(longs, ignore_index=True), bg, pd.concat(metas, ignore_index=True)


# ----------------------------------------------------------------------------
# Decennial census helpers
# ----------------------------------------------------------------------------
def canon(code: str) -> tuple[str, int] | None:
    """Normalise decennial cell codes to (table, cell):
    2000/2010 API 'P012003' / 'P012A003'; 2010/2020 data dictionary 'P0120003';
    2020 API 'P12_003N'."""
    m = re.fullmatch(r"([A-Z]+?)(\d+)([A-Z]{0,2})_(\d{3})N", code)
    if m:
        return f"{m.group(1)}{int(m.group(2))}{m.group(3)}", int(m.group(4))
    m = re.fullmatch(r"([A-Z]+?)(\d{3})([A-Z]{1,2})(\d{2,4})", code)
    if m:
        return f"{m.group(1)}{int(m.group(2))}{m.group(3)}", int(m.group(4))
    m = re.fullmatch(r"([A-Z]+?)(\d{6,8})", code)
    if m:  # 3+3 (API), 3+4 (data dictionary), 4+4 (one odd 2010 code 'H00010001')
        dg = m.group(2)
        k = 3 if len(dg) <= 7 else 4
        return f"{m.group(1)}{int(dg[:k])}", int(dg[k:])
    return None


def cname(table: str, cell: int) -> str:
    return f"{table}_{cell:03d}"


def dec_variables(year: int, ds: str) -> pd.DataFrame:
    """API variables.json for a decennial dataset -> table, cell, code, label."""
    p = fetch(f"{API}/{year}/dec/{ds}/variables.json",
              CRAW / "api_metadata" / f"dec{year}_{ds}" / "variables.json", min_bytes=1000)
    v = json.loads(p.read_text())["variables"]
    rows = []
    for k, x in v.items():
        c = canon(k)
        if c and x.get("group"):
            rows.append({"table": c[0], "cell": c[1], "variable": cname(*c), "api_code": k,
                         "label": x.get("label", ""), "concept": x.get("concept", ""),
                         "universe": x.get("universe")})
    return pd.DataFrame(rows).sort_values(["table", "cell"]).reset_index(drop=True)


def tnum(t: str) -> int:
    return int(re.sub(r"\D", "", t))


def layout_from_chart(chart: list[tuple[int, int, str, str]], var: pd.DataFrame) -> dict[int, list[str]]:
    """2000 SF1/SF3: segment -> ordered cell list, from the README segmentation
    chart (segment, n_items, first matrix, last matrix) for plain numbered
    tables (P1..P138, H1..H121). Validated against the item count."""
    out = {}
    for seg, n, first, last in chart:
        pre = re.match(r"[A-Z]+", first).group(0)
        tabs = sorted({t for t in var["table"] if re.fullmatch(pre + r"\d+", t)
                       and tnum(first) <= tnum(t) <= tnum(last)}, key=tnum)
        cells = var[var["table"].isin(tabs)].copy()
        cells["o"] = cells["table"].map(tnum)
        cells = cells.sort_values(["o", "cell"])["variable"].tolist()
        if len(cells) != n:
            raise ValueError(f"segment {seg}: expected {n} items, metadata gives {len(cells)}")
        out[seg] = cells
    return out


def read_segment(fobj, cells: list[str], keep: set[int], sep=",", want: set[str] | None = None) -> pd.DataFrame:
    """Read one data segment (FILEID,STUSAB,CHARITER,CIFSN,LOGRECNO,cells...)."""
    names = ["FILEID", "STUSAB", "CHARITER", "CIFSN", "LOGRECNO"] + cells
    use = ["LOGRECNO"] + [c for c in cells if want is None or c in want]
    df = pd.read_csv(fobj, sep=sep, header=None, names=names, usecols=use, dtype=str,
                     encoding="latin-1")
    df["LOGRECNO"] = df["LOGRECNO"].astype(int)
    df = df[df["LOGRECNO"].isin(keep)]
    for c in use[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.set_index("LOGRECNO")


def fixed_geo(fobj, spec: dict[str, tuple[int, int]], sumlevs: tuple[str, ...]) -> pd.DataFrame:
    rows = []
    for raw in fobj:
        line = raw.decode("latin-1") if isinstance(raw, bytes) else raw
        r = {k: line[a - 1:b].strip() for k, (a, b) in spec.items()}
        if r["SUMLEV"] in sumlevs and r["GEOCOMP"] == "00":
            rows.append(r)
    g = pd.DataFrame(rows)
    g["LOGRECNO"] = g["LOGRECNO"].astype(int)
    return g


# 2000 SF1/SF3 & 2010 SF1 geographic header (fixed width, 1-based positions)
GEO2000 = {"SUMLEV": (9, 11), "GEOCOMP": (12, 13), "LOGRECNO": (19, 25), "STATE": (30, 31),
           "COUNTY": (32, 34), "COUSUB": (37, 41), "AREALAND": (173, 186), "NAME": (201, 290)}
GEO2010 = {"SUMLEV": (9, 11), "GEOCOMP": (12, 13), "LOGRECNO": (19, 25), "STATE": (28, 29),
           "COUNTY": (30, 32), "COUSUB": (37, 41), "AREALAND": (199, 212), "NAME": (227, 316)}

SF1_2000_CHART = [(1, 222, "P1", "P5"), (2, 238, "P6", "P18"), (3, 236, "P19", "P33"),
                  (4, 149, "P34", "P45"), (37, 217, "H1", "H20")]
SF3_2000_CHART = [(1, 248, "P1", "P14"), (2, 218, "P15", "P24"), (3, 241, "P25", "P37"),
                  (4, 227, "P38", "P46"), (5, 220, "P47", "P50"), (6, 250, "P51", "P67"),
                  (7, 213, "P68", "P91"), (56, 127, "H1", "H18"), (60, 248, "H69", "H86")]
DEC_TABLES = {
    (2000, "sf1"): ["P1", "P4", "P6", "P12", "P13", "P15", "P37", "H1", "H3", "H4"],
    (2000, "sf3"): ["P1", "P21", "P30", "P37", "P43", "P49", "P50", "P53", "P82", "P87",
                    "H1", "H7", "H85"],
    (2010, "sf1"): ["P1", "P9", "P11", "P12", "P13", "P42", "H1", "H3", "H4"],
    (2020, "pl"): ["P1", "P2", "P3", "P4", "P5", "H1"],
    (2020, "dhc"): ["P12", "P13", "H4"],
}


def dec2000(ds: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Census 2000 SF1 or SF3, MA county subdivisions. Returns (wide cells by
    cousub, geo, variables metadata)."""
    sf = {"sf1": ("Summary_File_1", "uf1", SF1_2000_CHART), "sf3": ("Summary_File_3", "uf3", SF3_2000_CHART)}
    folder, ext, chart = sf[ds]
    var = dec_variables(2000, ds)
    lay = layout_from_chart(chart, var)
    tabs = DEC_TABLES[(2000, ds)]
    want = set(var.loc[var["table"].isin(tabs), "variable"])
    base = f"{WWW2}/census_2000/datasets/{folder}/Massachusetts/"
    d = CRAW / f"dec2000_{ds}"
    fetch(base + f"0README_{ds.upper()}.txt", d / f"0README_{ds.upper()}.txt")
    gz = fetch(base + f"mageo_{ext}.zip", d / f"mageo_{ext}.zip")
    with zipfile.ZipFile(gz) as z:
        geo = fixed_geo(z.open(z.namelist()[0]), GEO2000, ("060",))
    keep = set(geo["LOGRECNO"])
    parts = []
    for seg, cells in lay.items():
        if not want & set(cells):
            continue
        zp = fetch(base + f"ma{seg:05d}_{ext}.zip", d / f"ma{seg:05d}_{ext}.zip")
        with zipfile.ZipFile(zp) as z:
            parts.append(read_segment(z.open(z.namelist()[0]), cells, keep, want=want))
    wide = pd.concat(parts, axis=1)
    return wide, geo, var[var["table"].isin(tabs)]


def dec2010() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    from access_parser import AccessParser
    var = dec_variables(2010, "sf1")
    d = CRAW / "dec2010_sf1"
    mdb = fetch(f"{WWW2}/census_2010/04-Summary_File_1/SF1_Access2003.mdb", d / "SF1_Access2003.mdb")
    dd = pd.DataFrame(AccessParser(str(mdb)).parse_table("DATA_FIELD_DESCRIPTORS"))
    dd = dd[dd["FIELD CODE"].notna() & (dd["FIELD CODE"].astype(str).str.strip() != "")]
    dd = dd.sort_values("SORT ID")
    dd["variable"] = dd["FIELD CODE"].map(lambda c: cname(*canon(c)))
    lay = {int(s): g["variable"].tolist() for s, g in dd.groupby("SEGMENT", sort=False)}
    tabs = DEC_TABLES[(2010, "sf1")]
    want = set(var.loc[var["table"].isin(tabs), "variable"])
    zp = fetch(f"{WWW2}/census_2010/04-Summary_File_1/Massachusetts/ma2010.sf1.zip", d / "ma2010.sf1.zip")
    with zipfile.ZipFile(zp) as z:
        geo = fixed_geo(z.open("mageo2010.sf1"), GEO2010, ("060",))
        keep = set(geo["LOGRECNO"])
        parts = []
        for seg, cells in lay.items():
            if want & set(cells):
                parts.append(read_segment(z.open(f"ma{seg:05d}2010.sf1"), cells, keep, want=want))
    return pd.concat(parts, axis=1), geo, var[var["table"].isin(tabs)]


# 2020 summary-file geographic header (pipe-delimited) field positions used
GEO2020 = {"SUMLEV": 2, "GEOCOMP": 4, "LOGRECNO": 7, "GEOID": 8, "GEOCODE": 9, "COUNTY": 14,
           "COUSUB": 17, "TRACT": 32, "BLKGRP": 33, "BLOCK": 34, "AREALAND": 84,
           "AREAWATR": 85, "NAME": 87, "POP100": 90, "HU100": 91, "INTPTLAT": 92, "INTPTLON": 93}


def geo2020(fobj, sumlevs) -> pd.DataFrame:
    g = pd.read_csv(fobj, sep="|", header=None, dtype=str, encoding="latin-1", keep_default_na=False)
    g = g[list(GEO2020.values()) + [g.columns[-1]]]
    g.columns = list(GEO2020) + ["_last"]
    g = g[g["SUMLEV"].isin(sumlevs) & (g["GEOCOMP"] == "00")].drop(columns="_last")
    assert g["INTPTLAT"].str.startswith(("+", "-")).all(), "2020 geo header layout mismatch"
    g["LOGRECNO"] = g["LOGRECNO"].astype(int)
    return g


def dec2020_pl() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """2020 PL 94-171 for MA: cousub (060), block group (150), block (750)."""
    var = dec_variables(2020, "pl")
    d = CRAW / "dec2020_pl"
    zp = fetch(f"{WWW2}/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171/Massachusetts/ma2020.pl.zip",
               d / "ma2020.pl.zip")
    fetch(f"{WWW2}/programs-surveys/decennial/2020/technical-documentation/complete-tech-docs/summary-file/2020Census_PL94_171Redistricting_StatesTechDoc_English.pdf",
          d / "2020Census_PL94_171Redistricting_StatesTechDoc_English.pdf")
    segs = {1: ["P1", "P2"], 2: ["P3", "P4", "H1"], 3: ["P5"]}
    lay = {s: var[var["table"].isin(t)].assign(o=lambda x: x["table"].map(t.index))
           .sort_values(["o", "cell"])["variable"].tolist() for s, t in segs.items()}
    out = {}
    with zipfile.ZipFile(zp) as z:
        geo = geo2020(z.open("mageo2020.pl"), ("060", "150", "750"))
        keep = set(geo["LOGRECNO"])
        parts = [read_segment(z.open(f"ma0000{s}2020.pl"), c, keep, sep="|") for s, c in lay.items()]
    wide = pd.concat(parts, axis=1)
    for sl in ("060", "150", "750"):
        g = geo[geo["SUMLEV"] == sl].set_index("LOGRECNO")
        out[sl] = g.join(wide, how="left")
    return out, var


def dec2020_dhc() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    var = dec_variables(2020, "dhc")
    d = CRAW / "dec2020_dhc"
    doc = f"{WWW2}/programs-surveys/decennial/2020/technical-documentation/complete-tech-docs/demographic-and-housing-characteristics-file-and-demographic-profile/"
    mx = fetch(doc + "2020-dhc-table-matrix.xlsx", d / "2020-dhc-table-matrix.xlsx")
    fetch(doc + "geoheader-2020-dhc-state.xlsx", d / "geoheader-2020-dhc-state.xlsx")
    m = pd.read_excel(mx, sheet_name=0, header=1, dtype=str)
    m.columns = ["ph", "table", "code", "segment", "maxsize", "contents"]
    m = m[m["code"].notna() & m["segment"].notna()]
    def dhc_var(table: str, code: str) -> str:
        table, code = table.strip(), code.strip()
        if re.search(r"[A-Z]$", table):  # lettered iteration tables: cell = trailing digits
            return cname(table, int(re.search(r"(\d+)$", code).group(1)))
        return cname(*canon(code))
    m["variable"] = [dhc_var(t, c) for t, c in zip(m["table"].ffill(), m["code"])]
    lay = {int(float(s)): g["variable"].tolist() for s, g in m.groupby("segment", sort=False)}
    tabs = DEC_TABLES[(2020, "dhc")]
    want = set(var.loc[var["table"].isin(tabs), "variable"])
    zp = fetch(f"{WWW2}/programs-surveys/decennial/2020/data/demographic-and-housing-characteristics-file/Massachusetts/ma2020.dhc.zip",
               d / "ma2020.dhc.zip")
    with zipfile.ZipFile(zp) as z:
        names = z.namelist()
        gname = [n for n in names if "geo" in n.lower()][0]
        geo = geo2020(z.open(gname), ("060",))
        keep = set(geo["LOGRECNO"])
        parts = []
        for seg, cells in lay.items():
            if want & set(cells):
                fn = [n for n in names if re.fullmatch(rf"ma{seg:05d}2020\.dhc", n)][0]
                parts.append(read_segment(z.open(fn), cells, keep, sep="|", want=want))
    return pd.concat(parts, axis=1), geo, var[var["table"].isin(tabs)]


# ----------------------------------------------------------------------------
# CVAP special tabulation (ACS 5-year), PEP sub-county estimates
# ----------------------------------------------------------------------------
def cvap_all() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Citizen Voting Age Population by race/ethnicity special tabulation.
    Each national zip (~33-56 MB) is downloaded, the MA rows of MCD.csv (and,
    for the latest vintage, BlockGr.csv) are extracted, then the zip is deleted
    (URL + sha256 stay in the manifest)."""
    mcd, bg = [], None
    for y in ACS_VINTAGES:
        d = CRAW / "cvap_special_tab" / str(y)
        out_mcd = d / "MCD.MA.csv"
        out_bg = d / "BlockGr.MA.csv"
        need_bg = y == ACS_LATEST and not out_bg.exists()
        if not out_mcd.exists() or need_bg:
            zname = f"CVAP_{y - 4}-{y}_ACS_csv_files.zip"
            zp = fetch_opt(f"{WWW2}/programs-surveys/decennial/rdo/datasets/{y}/{y}-cvap/{zname}", d / zname,
                           min_bytes=10_000)
            if zp is None:
                log(f"  CVAP {y}: not available")
                continue
            with zipfile.ZipFile(zp) as z:
                for n in z.namelist():
                    base = Path(n).name.lower()
                    tgt = {"mcd.csv": out_mcd, "blockgr.csv": out_bg if y == ACS_LATEST else None}.get(base)
                    if base.endswith(".pdf") or base.endswith(".docx"):
                        (d / Path(n).name).write_bytes(z.read(n))
                    if tgt is None:
                        continue
                    with z.open(n) as fi, open(tgt, "w", encoding="utf-8") as fo:
                        hdr = fi.readline().decode("latin-1")
                        fo.write(hdr)
                        for raw in fi:
                            line = raw.decode("latin-1")
                            if re.search(r",(060|150)\d*US25", line):
                                fo.write(line)
            zp.unlink()
        df = pd.read_csv(out_mcd, dtype=str)
        df.columns = [c.lower() for c in df.columns]
        df["vintage"] = y
        mcd.append(df)
        if y == ACS_LATEST and out_bg.exists():
            bg = pd.read_csv(out_bg, dtype=str)
            bg.columns = [c.lower() for c in bg.columns]
            bg["vintage"] = y
    return pd.concat(mcd, ignore_index=True), bg


def pep_all() -> pd.DataFrame:
    base = f"{WWW2}/programs-surveys/popest/datasets/"
    files = [
        ("2000-2010 intercensal", "2000-2010/intercensal/cities/sub-est00int.csv"),
        ("vintage 2020 (2010-2020)", "2010-2020/cities/SUB-EST2020_25.csv"),
        ("vintage 2025 (2020-2025)", "2020-2025/cities/totals/sub-est2025_25.csv"),
    ]
    out = []
    for series, rel in files:
        p = fetch(base + rel, CRAW / "pep" / Path(rel).name)
        df = pd.read_csv(p, dtype=str, encoding="latin-1")
        df = df[(df["STATE"].astype(int) == 25) & (df["SUMLEV"] == "061") & (df["COUSUB"] != "00000")]
        df["cousub_geoid"] = "25" + df["COUNTY"].str.zfill(3) + df["COUSUB"].str.zfill(5)
        vals = [c for c in df.columns if re.fullmatch(r"(POPESTIMATE|CENSUS|ESTIMATESBASE)\d{4}(POP)?", c)]
        long = df.melt(id_vars=["cousub_geoid", "NAME"], value_vars=vals, var_name="measure_raw", value_name="population")
        m = long["measure_raw"].str.extract(r"([A-Z]+?)(\d{4})")
        long["measure"] = m[0].str.lower().map({"popestimate": "estimate_jul1", "census": "census_apr1",
                                                 "estimatesbase": "estimates_base_apr1"})
        long["year"] = m[1].astype(int)
        long["series"] = series
        long["population"] = pd.to_numeric(long["population"], errors="coerce")
        out.append(long.rename(columns={"NAME": "pep_name"}).drop(columns="measure_raw"))
    return pd.concat(out, ignore_index=True)


# ----------------------------------------------------------------------------
# Derived (harmonised) columns
# ----------------------------------------------------------------------------
RACE = {"white alone": "white", "black or african american alone": "black",
        "american indian and alaska native alone": "aian", "asian alone": "asian",
        "native hawaiian and other pacific islander alone": "nhpi",
        "some other race alone": "other"}
AGE_BANDS = [("under18", 0, 17), ("18_29", 18, 29), ("30_44", 30, 44), ("45_64", 45, 64), ("65plus", 65, 200)]
OCC = [("management, business, science", "occ_mgmt_bus_sci_arts"),
       ("management, professional", "occ_mgmt_prof_related"),
       ("service", "occ_service"), ("sales and office", "occ_sales_office"),
       ("natural resources, construction", "occ_natres_constr_maint"),
       ("farming, fishing", "occ_farm_fish_forest"),
       ("construction, extraction", "occ_constr_extract_maint"),
       ("production, transportation", "occ_prod_transp_moving")]
IND = [("agriculture", "ind_agri_mining"), ("construction", "ind_construction"),
       ("manufacturing", "ind_manufacturing"), ("wholesale", "ind_wholesale"),
       ("retail", "ind_retail"), ("transportation", "ind_transp_util"),
       ("information", "ind_information"), ("finance", "ind_finance_re"),
       ("professional", "ind_prof_sci_mgmt_admin"), ("educational", "ind_educ_health_social"),
       ("arts", "ind_arts_ent_food"), ("other services", "ind_other_services"),
       ("public administration", "ind_public_admin")]


def age_start(s: str) -> int | None:
    if s.startswith("under"):
        return 0
    m = re.match(r"(\d+)", s)
    return int(m.group(1)) if m else None


def edu_cat(leaf: str) -> str:
    if "bachelor" in leaf:
        return "ba"
    if any(k in leaf for k in ("master", "professional", "doctorate")):
        return "grad"
    if "associate" in leaf or "college" in leaf:
        return "some_college"
    if "high school graduate" in leaf or "ged" in leaf or "regular high school diploma" in leaf:
        return "hs"
    return "lt_hs"


class Cells:
    """Estimates (E) and optional MOEs (M), wide by cell code, + label paths."""

    def __init__(self, E: pd.DataFrame, M: pd.DataFrame | None, labels: dict[str, list[str]]):
        self.E, self.M = E, M
        self.lab = {c: p for c, p in labels.items() if c in E.columns}

    def codes(self, table, pred=lambda p: True, leaf=False):
        cs = [c for c, p in self.lab.items() if c.rsplit("_", 1)[0] == table and p and pred(p)]
        if leaf:
            allp = [tuple(p) for c, p in self.lab.items() if c.rsplit("_", 1)[0] == table]
            cs = [c for c in cs if not any(len(q) > len(self.lab[c]) and q[:len(self.lab[c])] == tuple(self.lab[c]) for q in allp)]
        return sorted(cs)

    def sum(self, codes):
        if not codes:
            return None
        e = self.E[codes].sum(axis=1, min_count=len(codes))
        m = None
        if self.M is not None:
            m = np.sqrt((self.M[codes] ** 2).sum(axis=1, min_count=len(codes)))
        return e, m


def derive(C: Cells, R: dict[str, str]) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """Build harmonised columns. R maps role -> table id (absent role = skip)."""
    cols, used = {}, {}

    def put(name, codes):
        r = C.sum(codes)
        if r is not None:
            cols[name] = r
            used[name] = codes

    def tot(t):
        return [f"{t}_001"] if f"{t}_001" in C.lab else []

    if "pop" in R:
        put("pop_total", tot(R["pop"]))
    if "sexage" in R:
        t = R["sexage"]
        leaves = C.codes(t, lambda p: len(p) == 2)
        for b, lo, hi in AGE_BANDS:
            put(f"pop_{b}", [c for c in leaves if lo <= age_start(C.lab[c][1]) <= hi])
        put("pop_18plus", [c for c in leaves if age_start(C.lab[c][1]) >= 18])
    if "median_age" in R:
        put("median_age", tot(R["median_age"]))
    for role, pre in (("race", "pop"), ("vap_race", "vap")):
        if role not in R:
            continue
        t = R[role]
        if pre == "vap":
            put("vap_total", tot(t))
        put(f"{pre}_hisp", C.codes(t, lambda p: p == ["hispanic or latino"]))
        for leaf, short in RACE.items():
            put(f"{pre}_nh_{short}", C.codes(t, lambda p, leaf=leaf: len(p) <= 3 and p[0] == "not hispanic or latino" and p[-1] == leaf))
        put(f"{pre}_nh_two_plus", C.codes(t, lambda p: len(p) == 2 and p[0] == "not hispanic or latino"
                                          and p[-1] in ("two or more races", "population of two or more races")))
    if "nativity" in R:
        t = R["nativity"]
        put("pop_nativity_universe", tot(t))
        put("pop_native", C.codes(t, lambda p: p in (["native"],) or (len(p) == 1 and p[0].startswith("u.s. citizen, born"))))
        put("pop_naturalized", C.codes(t, lambda p: "naturaliz" in p[-1] and len(p) <= 2))
        put("pop_noncitizen", C.codes(t, lambda p: p[-1] in ("not a u.s. citizen", "not a citizen") and len(p) <= 2))
        put("pop_foreign_born", used.get("pop_naturalized", []) + used.get("pop_noncitizen", []))
    if "cvap" in R:
        put("cvap_total", tot(R["cvap"]))
    if "cvap_alt" in R:
        put("cvap_b05003", C.codes(R["cvap_alt"], lambda p: len(p) >= 3 and p[1] == "18 years and over"
                                   and (p[-1] == "native" or "naturaliz" in p[-1]), leaf=True))
    if "edu" in R:
        t = R["edu"]
        put("pop_25plus", tot(t))
        leaves = C.codes(t, lambda p: len(p) >= 1, leaf=True)
        leaves = [c for c in leaves if C.lab[c][-1] not in ("male", "female")]
        cats = {c: edu_cat(C.lab[c][-1]) for c in leaves}
        for k in ("lt_hs", "hs", "some_college", "ba", "grad"):
            put(f"edu_{k}", [c for c, v in cats.items() if v == k])
        put("edu_ba_plus", [c for c, v in cats.items() if v in ("ba", "grad")])
    if "pov" in R:
        t = R["pov"]
        put("pov_universe", tot(t))
        put("pov_below", C.codes(t, lambda p: len(p) == 1 and "below poverty" in p[0]))
    if "mhi" in R:
        put("med_hh_income", tot(R["mhi"]))
    if "pci" in R:
        put("per_capita_income", tot(R["pci"]))
    if "labor" in R:
        t = R["labor"]
        put("pop_16plus", tot(t))
        put("lf_civ_employed", C.codes(t, lambda p: p[-1] == "employed"))
        put("lf_civ_unemployed", C.codes(t, lambda p: p[-1] == "unemployed"))
        put("lf_armed_forces", C.codes(t, lambda p: p[-1] in ("in armed forces", "armed forces")))
        put("lf_not_in_lf", C.codes(t, lambda p: p[-1] == "not in labor force"))
        put("lf_civilian", used.get("lf_civ_employed", []) + used.get("lf_civ_unemployed", []))
        put("lf_total", used.get("lf_civilian", []) + used.get("lf_armed_forces", []))
    for role, spec in (("occ", OCC), ("ind", IND)):
        if role not in R:
            continue
        t = R[role]
        put(f"{role}_universe", tot(t))
        top = C.codes(t, lambda p: len(p) == 2 and p[0] in ("male", "female"))
        for key, name in spec:
            put(name, [c for c in top if C.lab[c][1].startswith(key)])
    if "commute" in R:
        t = R["commute"]
        put("workers_16plus", tot(t))
        put("commute_drove_alone", C.codes(t, lambda p: p[-1] == "drove alone"))
        put("commute_carpool", C.codes(t, lambda p: p == ["car, truck, or van", "carpooled"]))
        put("commute_transit", C.codes(t, lambda p: len(p) == 1 and p[0].startswith("public transportation")))
        put("commute_walked", C.codes(t, lambda p: p == ["walked"]))
        put("commute_bicycle", C.codes(t, lambda p: p == ["bicycle"]))
        put("commute_wfh", C.codes(t, lambda p: p[-1] in ("worked at home", "worked from home")))
    if "hu" in R:
        put("housing_units", tot(R["hu"]))
    if "occupancy" in R:
        put("hu_occupied", C.codes(R["occupancy"], lambda p: p == ["occupied"]))
        put("hu_vacant", C.codes(R["occupancy"], lambda p: p == ["vacant"]))
    if "tenure" in R:
        t = R["tenure"]
        put("hu_occupied_tenure", tot(t))
        put("hu_owner_occ", C.codes(t, lambda p: len(p) == 1 and p[0].startswith("own")))
        put("hu_renter_occ", C.codes(t, lambda p: p == ["renter occupied"]))
    if "mhv" in R:
        put("med_home_value", tot(R["mhv"]))
    if "gq" in R:
        t = R["gq"]
        put("gq_total", tot(t))
        put("gq_institutional", C.codes(t, lambda p: len(p) == 1 and p[0].startswith("institutionalized")))
        put("gq_noninstitutional", C.codes(t, lambda p: len(p) == 1 and p[0].startswith("noninstitutionalized")))
        put("gq_correctional", C.codes(t, lambda p: len(p) == 2 and ("correctional" in p[1] or "juvenile" in p[1])))
        put("gq_college", C.codes(t, lambda p: len(p) == 2 and "college" in p[1]))
        put("gq_military", C.codes(t, lambda p: len(p) == 2 and "military" in p[1]))
    est = pd.DataFrame({k: v[0] for k, v in cols.items()})
    moe = {f"{k}_moe": v[1] for k, v in cols.items() if v[1] is not None}
    if moe:
        est = pd.concat([est, pd.DataFrame(moe)], axis=1)
    return est, used


PCTS = [  # (pct column, numerator, denominator)
    *[(f"pct_{b}", f"pop_{b}", "pop_total") for b, _, _ in AGE_BANDS],
    ("pct_18plus", "pop_18plus", "pop_total"),
    *[(f"pct_{x}", f"pop_{x}", "pop_total") for x in ["hisp"] + [f"nh_{r}" for r in RACE.values()] + ["nh_two_plus"]],
    *[(f"pct_vap_{x}", f"vap_{x}", "vap_total") for x in ["hisp"] + [f"nh_{r}" for r in RACE.values()] + ["nh_two_plus"]],
    ("pct_foreign_born", "pop_foreign_born", "pop_nativity_universe"),
    ("pct_naturalized", "pop_naturalized", "pop_nativity_universe"),
    ("pct_noncitizen", "pop_noncitizen", "pop_nativity_universe"),
    *[(f"pct_edu_{k}", f"edu_{k}", "pop_25plus") for k in ("lt_hs", "hs", "some_college", "ba", "grad", "ba_plus")],
    ("pct_poverty", "pov_below", "pov_universe"),
    ("unemployment_rate", "lf_civ_unemployed", "lf_civilian"),
    ("lf_participation_rate", "lf_total", "pop_16plus"),
    *[(f"pct_{n}", n, "occ_universe") for _, n in OCC],
    *[(f"pct_{n}", n, "ind_universe") for _, n in IND],
    *[(f"pct_{c}", c, "workers_16plus") for c in ("commute_drove_alone", "commute_carpool", "commute_transit",
                                                  "commute_walked", "commute_bicycle", "commute_wfh")],
    ("pct_owner_occ", "hu_owner_occ", "hu_occupied_tenure"),
    ("pct_renter_occ", "hu_renter_occ", "hu_occupied_tenure"),
    ("pct_vacant", "hu_vacant", "housing_units"),
    ("pct_gq", "gq_total", "pop_total"),
    ("pct_gq_college", "gq_college", "pop_total"),
    ("cvap_share_of_pop", "cvap_total", "pop_total"),
]


def add_pcts(df: pd.DataFrame, with_moe: bool) -> pd.DataFrame:
    new = {}
    for pc, num, den in PCTS:
        if num not in df or den not in df:
            continue
        d = df[den].where(df[den] > 0)
        p = df[num] / d
        new[pc] = 100 * p
        if with_moe and f"{num}_moe" in df and f"{den}_moe" in df:
            a = df[f"{num}_moe"] ** 2 - p ** 2 * df[f"{den}_moe"] ** 2
            b = df[f"{num}_moe"] ** 2 + p ** 2 * df[f"{den}_moe"] ** 2  # ratio formula fallback
            new[f"{pc}_moe"] = 100 * np.sqrt(a.where(a >= 0, b)) / d
    return pd.concat([df, pd.DataFrame(new, index=df.index)], axis=1)


# ----------------------------------------------------------------------------
# Geography: map source county-subdivision codes/names to town_id
# ----------------------------------------------------------------------------
def _nm(s: str) -> str:
    from common import norm_town
    s = str(s).split(",")[0].strip().lower()
    s = re.sub(r"(\s+(town|city))+$", "", s)
    return norm_town(s)


def resolve_towns(src: pd.DataFrame) -> pd.DataFrame:
    """src has cousub_src (10-digit) and name. Adds town_id, cousub_geoid
    (current 2020 code from the crosswalk) and match_method."""
    towns = load_towns()
    t = towns.assign(_k=towns["county_fips"] + "|" + towns["town_name"].map(_nm))
    by_geoid = dict(zip(towns["cousub_geoid"], towns["town_id"]))
    by_name = dict(zip(t["_k"], t["town_id"]))
    out = src.copy()
    tid = out["cousub_src"].map(by_geoid).astype("Float64")
    nd = out["cousub_src"].str[-5:] == "00000"
    ntid = (out["cousub_src"].str[:5] + "|" + out["name"].map(_nm)).map(by_name).astype("Float64").where(~nd)
    out["town_id"] = tid.fillna(ntid)
    out["match_method"] = np.select([tid.notna().to_numpy(dtype=bool), ntid.notna().to_numpy(dtype=bool)],
                                    ["geoid", "county+name"], default=None)
    out["town_id"] = out["town_id"].astype("Int64")
    out["cousub_geoid"] = out["town_id"].map(dict(zip(towns["town_id"], towns["cousub_geoid"])))
    return out


QA: list[dict] = []


def qa_record(product: str, vintage, keyed: pd.DataFrame, **extra):
    """keyed: one row per source cousub incl. 00000 rows, after resolve_towns."""
    towns = load_towns()
    nd = keyed["cousub_src"].str[-5:] == "00000"
    m = keyed[~nd]
    missing = sorted(set(towns["town_id"]) - set(m["town_id"].dropna().astype(int)))
    dup = m["town_id"].dropna()[m["town_id"].dropna().duplicated()].tolist()
    rec = {"product": product, "vintage": vintage, "n_cousub_rows": len(keyed),
           "n_not_defined_00000": int(nd.sum()), "n_towns_matched": m["town_id"].nunique(),
           "n_matched_by_name": int((m["match_method"] == "county+name").sum()),
           "renamed_or_recoded": "; ".join(f"{r.cousub_src}->{r.cousub_geoid} ({r['name']})" for _, r in
                                           m[m["match_method"] == "county+name"].iterrows())[:2000],
           "unmatched_source": "; ".join(f"{r.cousub_src} {r['name']}" for _, r in m[m["town_id"].isna()].iterrows()),
           "missing_town_ids": " ".join(map(str, missing)), "duplicate_town_ids": " ".join(map(str, dup))}
    rec.update(extra)
    QA.append(rec)


def finish_keys(df: pd.DataFrame, product: str, vintage, idcol="cousub_src", namecol="name", **extra) -> pd.DataFrame:
    keys = resolve_towns(df[[idcol, namecol]].drop_duplicates().rename(columns={idcol: "cousub_src", namecol: "name"}))
    qa_record(product, vintage, keys, **extra)
    keys = keys[keys["town_id"].notna()]
    return df.merge(keys[["cousub_src", "town_id", "cousub_geoid", "match_method"]],
                    left_on=idcol, right_on="cousub_src", how="inner")


def front(df: pd.DataFrame, first: list[str]) -> pd.DataFrame:
    return df[first + [c for c in df.columns if c not in first]]


USED: list[dict] = []   # derived column -> source cells, per product/vintage


def note_used(product, vintage, used):
    for col, codes in used.items():
        USED.append({"product": product, "vintage": vintage, "column": col, "codes": "+".join(codes)})


# ----------------------------------------------------------------------------
# Build processed tables
# ----------------------------------------------------------------------------
def acs_roles(tables: set[str]) -> dict[str, str]:
    R = {"pop": "B01003", "sexage": "B01001", "median_age": "B01002", "race": "B03002",
         "nativity": "B05001", "cvap": "B29001", "cvap_alt": "B05003", "edu": "B15002",
         "pov": "B17001", "mhi": "B19013", "pci": "B19301",
         "labor": "B23025" if "B23025" in tables else "B23001",
         "occ": "C24010", "ind": "C24030", "commute": "B08301", "hu": "B25001",
         "tenure": "B25003", "mhv": "B25077"}
    return {k: v for k, v in R.items() if v in tables}


def acs_period(v: int) -> str:
    return f"{v - 4}-{v}"


def acs_clean_long(long: pd.DataFrame) -> pd.DataFrame:
    long = long.copy()
    long["estimate"], long["estimate_sentinel"] = clean_sentinel(long["estimate"])
    long["moe"], long["moe_sentinel"] = clean_sentinel(long["moe"])
    long["table"] = long["variable"].str[:6]
    return long


def acs_wide(long: pd.DataFrame, meta: pd.DataFrame, idx: str, product: str, vintage: int) -> pd.DataFrame:
    E = long.pivot_table(index=idx, columns="variable", values="estimate", aggfunc="first")
    M = long.pivot_table(index=idx, columns="variable", values="moe", aggfunc="first").reindex(columns=E.columns)
    mv = meta[meta["vintage"] == vintage]
    labels = {r.variable: norm_label(r.label) for r in mv.itertuples()}
    tabs = set(long["table"].unique())
    est, used = derive(Cells(E, M, labels), acs_roles(tabs))
    note_used(product, vintage, used)
    return add_pcts(est, with_moe=True)


def build_acs(long: pd.DataFrame, bg: pd.DataFrame, meta: pd.DataFrame, towns: pd.DataFrame):
    long = acs_clean_long(long)
    cs = long[long["sumlev"] == "060"].rename(columns={"geoid": "cousub_src"})
    out_long, wides = [], []
    for v, g in cs.groupby("vintage"):
        sent_e = int(g["estimate_sentinel"].notna().sum())
        sent_m = int(g["moe_sentinel"].notna().sum())
        k = finish_keys(g, "acs5", v, n_sentinel_estimates=sent_e, n_sentinel_moes=sent_m,
                        n_null_estimates=int(g["estimate"].isna().sum()),
                        tables=" ".join(sorted(g["table"].unique())))
        out_long.append(k)
        w = acs_wide(k, meta, "town_id", "acs5", v).reset_index()
        w["vintage"] = v
        wides.append(w)
    L = pd.concat(out_long, ignore_index=True)
    L["acs_period"] = L["vintage"].map(acs_period)
    L = L.rename(columns={"cousub_src": "cousub_geoid_source"})
    L = front(L[["town_id", "cousub_geoid", "cousub_geoid_source", "vintage", "acs_period", "table",
                 "variable", "estimate", "moe", "estimate_sentinel", "moe_sentinel"]],
              ["town_id", "cousub_geoid"]).sort_values(["vintage", "town_id", "variable"])
    write_table(L, OUT / "acs5_municipal_long")
    W = pd.concat(wides, ignore_index=True)
    W = W.merge(towns[["town_id", "cousub_geoid", "town_name", "county_name", "aland_sqmi_2020"]], on="town_id")
    W["acs_period"] = W["vintage"].map(acs_period)
    W["pop_density_sqmi_aland2020"] = W["pop_total"] / W["aland_sqmi_2020"]
    W = front(W, ["town_id", "cousub_geoid", "town_name", "county_name", "vintage", "acs_period"])
    W = W.sort_values(["vintage", "town_id"])
    write_table(W, OUT / "acs5_municipal")
    log(f"acs5_municipal: {W.shape}, long {L.shape}")

    # block groups (latest vintage)
    b = acs_clean_long(bg).rename(columns={"geoid": "bg_geoid"})
    BL = b[["bg_geoid", "vintage", "table", "variable", "estimate", "moe", "estimate_sentinel", "moe_sentinel"]]
    write_table(BL.sort_values(["bg_geoid", "variable"]), OUT / f"acs5_blockgroup_{ACS_LATEST}_long")
    BW = acs_wide(b, meta, "bg_geoid", "acs5_blockgroup", ACS_LATEST).reset_index()
    BW.insert(1, "county_fips", BW["bg_geoid"].str[:5])
    BW.insert(2, "tract_geoid", BW["bg_geoid"].str[:11])
    BW.insert(3, "vintage", ACS_LATEST)
    BW.insert(4, "acs_period", acs_period(ACS_LATEST))
    write_table(BW, OUT / f"acs5_blockgroup_{ACS_LATEST}")
    QA.append({"product": "acs5_blockgroup", "vintage": ACS_LATEST, "n_cousub_rows": None,
               "n_blockgroups": BW["bg_geoid"].nunique(),
               "tables": " ".join(sorted(b["table"].unique())),
               "n_sentinel_estimates": int(b["estimate_sentinel"].notna().sum()),
               "n_sentinel_moes": int(b["moe_sentinel"].notna().sum())})
    log(f"acs5_blockgroup: {BW.shape}, long {BL.shape}")
    return W


def dec_cells(wide: pd.DataFrame, var: pd.DataFrame) -> Cells:
    labels = {r.variable: norm_label(r.label) for r in var.itertuples()}
    return Cells(wide, None, labels)


DEC_ROLES = {
    "2000_sf1": {"pop": "P1", "race": "P4", "vap_race": "P6", "sexage": "P12", "median_age": "P13",
                 "hu": "H1", "occupancy": "H3", "tenure": "H4", "gq": "P37"},
    "2010_sf1": {"pop": "P1", "race": "P9", "vap_race": "P11", "sexage": "P12", "median_age": "P13",
                 "hu": "H1", "occupancy": "H3", "tenure": "H4", "gq": "P42"},
    "2020_pl": {"pop": "P1", "race": "P2", "vap_race": "P4", "hu": "H1", "occupancy": "H1", "gq": "P5"},
    "2020_dhc": {"sexage": "P12", "median_age": "P13", "tenure": "H4"},
    "2000_sf3": {"pop": "P1", "nativity": "P21", "edu": "P37", "pov": "P87", "mhi": "P53", "pci": "P82",
                 "labor": "P43", "occ": "P50", "ind": "P49", "commute": "P30", "hu": "H1",
                 "tenure": "H7", "mhv": "H85"},
}


def dec_keyed(wide, geo, product, year):
    g = geo.set_index("LOGRECNO")
    g = g.assign(cousub_src="25" + g["COUNTY"] + g["COUSUB"], name=g["NAME"])
    df = g[["cousub_src", "name", "AREALAND"]].join(wide).copy()
    return finish_keys(df.reset_index(), product, year)


def dec_long(k: pd.DataFrame, var: pd.DataFrame, year, dataset) -> pd.DataFrame:
    cols = [c for c in var["variable"] if c in k.columns]
    L = k.melt(id_vars=["town_id", "cousub_geoid", "cousub_src"], value_vars=cols,
               var_name="variable", value_name="value")
    L["census_year"], L["dataset"] = year, dataset
    L["table"] = L["variable"].str.rsplit("_", n=1).str[0]
    return L


def build_decennial(dec: dict, towns: pd.DataFrame):
    rows, longs = [], []
    gaz = gazetteer_2010()
    for key, year, ds in (("2000sf1", 2000, "sf1"), ("2010", 2010, "sf1")):
        wide, geo, var = dec[key]
        k = dec_keyed(wide, geo, f"dec{year}_{ds}", year)
        est, used = derive(dec_cells(k.set_index("town_id")[wide.columns], var), DEC_ROLES[f"{year}_{ds}"])
        note_used(f"dec{year}_{ds}", year, used)
        a = k.set_index("town_id")["AREALAND"].astype(float) / 2_589_988.110336
        est["aland_sqmi_census"] = a if year == 2000 else est.index.map(gaz)
        est["census_year"] = year
        est["source"] = f"{year} SF1"
        rows.append(est.reset_index())
        longs.append(dec_long(k, var, year, f"sf1"))
    # 2020: PL (race, VAP, GQ, housing units) + DHC (age, tenure)
    pl, plvar = dec["pl"]
    plc = [c for c in pl["060"].columns if re.fullmatch(r"[PH]\d+_\d{3}", c)]
    k = dec_keyed(pl["060"][plc], pl["060"].drop(columns=plc).reset_index(), "dec2020_pl", 2020)
    e1, u1 = derive(dec_cells(k.set_index("town_id")[[c for c in k.columns if re.fullmatch(r"[PH]\d+_\d{3}", c)]], plvar),
                    DEC_ROLES["2020_pl"])
    wide, geo, dvar = dec["dhc"]
    k2 = dec_keyed(wide, geo, "dec2020_dhc", 2020)
    e2, u2 = derive(dec_cells(k2.set_index("town_id")[wide.columns], dvar), DEC_ROLES["2020_dhc"])
    note_used("dec2020_pl", 2020, u1)
    note_used("dec2020_dhc", 2020, u2)
    e = e1.join(e2, how="outer")
    e["aland_sqmi_census"] = e.index.map(dict(zip(towns["town_id"], towns["aland_sqmi_2020"])))
    e["census_year"], e["source"] = 2020, "2020 PL 94-171 + DHC"
    rows.append(e.reset_index())
    longs += [dec_long(k, plvar[plvar["table"].isin(DEC_TABLES[(2020, "pl")])], 2020, "pl"),
              dec_long(k2, dvar, 2020, "dhc")]

    D = pd.concat(rows, ignore_index=True)
    D = add_pcts(D, with_moe=False)
    D = D.merge(towns[["town_id", "cousub_geoid", "town_name", "county_name", "aland_sqmi_2020"]], on="town_id")
    D["pop_density_sqmi_aland2020"] = D["pop_total"] / D["aland_sqmi_2020"]
    D["pop_density_sqmi_census_area"] = D["pop_total"] / D["aland_sqmi_census"]
    D = front(D, ["town_id", "cousub_geoid", "town_name", "county_name", "census_year", "source"])
    write_table(D.sort_values(["census_year", "town_id"]), OUT / "decennial_municipal")
    L = pd.concat(longs, ignore_index=True).rename(columns={"cousub_src": "cousub_geoid_source"})
    L = front(L, ["town_id", "cousub_geoid", "cousub_geoid_source", "census_year", "dataset", "table", "variable", "value"])
    write_table(L.sort_values(["census_year", "dataset", "town_id", "variable"]), OUT / "decennial_municipal_long")
    log(f"decennial_municipal: {D.shape}, long {L.shape}")

    # 2000 SF3 (sample data: education, income, occupation, ...)
    wide, geo, var = dec["2000sf3"]
    k = dec_keyed(wide, geo, "dec2000_sf3", 2000)
    est, used = derive(dec_cells(k.set_index("town_id")[wide.columns], var), DEC_ROLES["2000_sf3"])
    note_used("dec2000_sf3", 2000, used)
    S3 = add_pcts(est, with_moe=False).reset_index()
    S3 = S3.merge(towns[["town_id", "cousub_geoid", "town_name", "county_name"]], on="town_id")
    S3["census_year"] = 2000
    S3 = front(S3, ["town_id", "cousub_geoid", "town_name", "county_name", "census_year"])
    write_table(S3.sort_values("town_id"), OUT / "dec2000_sf3_municipal")
    L3 = dec_long(k, var, 2000, "sf3").rename(columns={"cousub_src": "cousub_geoid_source"})
    write_table(front(L3, ["town_id", "cousub_geoid", "cousub_geoid_source", "census_year", "dataset", "table", "variable", "value"])
                .sort_values(["town_id", "variable"]), OUT / "dec2000_sf3_municipal_long")
    log(f"dec2000_sf3_municipal: {S3.shape}")

    # 2020 PL block groups and blocks
    for sl, name, gid in (("150", "blockgroup", "bg_geoid"), ("750", "block", "block_geoid")):
        g = pl[sl]
        cells = [c for c in g.columns if re.fullmatch(r"[PH]\d+_\d{3}", c)]
        est, used = derive(dec_cells(g[cells], plvar), DEC_ROLES["2020_pl"])
        note_used(f"dec2020_pl_{name}", 2020, used)
        est = add_pcts(est, with_moe=False)
        base = pd.DataFrame({gid: g["GEOCODE"], "county_fips": "25" + g["COUNTY"],
                             "tract_geoid": "25" + g["COUNTY"] + g["TRACT"]}, index=g.index)
        if sl == "750":
            base["bg_geoid"] = base[gid].str[:12]
            base["cousub_src"] = "25" + g["COUNTY"] + g["COUSUB"]
            cmap = dict(zip(towns["cousub_geoid"], towns["town_id"]))
            base["town_id"] = base["cousub_src"].map(cmap).astype("Int64")
            base = base.rename(columns={"cousub_src": "cousub_geoid"})
        base["aland_sqm"] = pd.to_numeric(g["AREALAND"])
        base["awater_sqm"] = pd.to_numeric(g["AREAWATR"])
        base["intptlat"], base["intptlon"] = g["INTPTLAT"].astype(float), g["INTPTLON"].astype(float)
        out = base.join(est)
        if sl == "150":
            out = out.join(g[cells])  # keep every PL cell at block-group level
        write_table(out.sort_values(gid), OUT / f"dec2020_pl_{name}")
        QA.append({"product": f"dec2020_pl_{name}", "vintage": 2020, f"n_{name}s": len(out),
                   "pop_total_sum": float(out["pop_total"].sum())})
        log(f"dec2020_pl_{name}: {out.shape}")
    return D


def gazetteer_2010() -> dict:
    zp = RAW / "boundaries" / "census_gazetteer" / "2010_Gaz_cousubs_national.zip"
    if not zp.exists():
        zp = fetch("https://www2.census.gov/geo/docs/maps-data/data/gazetteer/Gaz_cousubs_national.zip",
                   CRAW / "gazetteer" / "Gaz_cousubs_national.zip")
    with zipfile.ZipFile(zp) as z:
        g = pd.read_csv(z.open(z.namelist()[0]), sep="\t", dtype={"GEOID": str}, encoding="latin-1")
    g.columns = [c.strip() for c in g.columns]
    g = g[g["GEOID"].str.startswith("25")]
    keys = resolve_towns(pd.DataFrame({"cousub_src": g["GEOID"], "name": g["NAME"]}))
    keys["aland"] = g["ALAND_SQMI"].values
    return dict(zip(keys["town_id"].dropna().astype(int), keys.loc[keys["town_id"].notna(), "aland"]))


CVAP_LINES = {1: "total", 2: "nh_total", 3: "nh_aian", 4: "nh_asian", 5: "nh_black", 6: "nh_nhpi",
              7: "nh_white", 8: "nh_aian_white", 9: "nh_asian_white", 10: "nh_black_white",
              11: "nh_aian_black", 12: "nh_other_multi", 13: "hisp"}


def cvap_wide(df: pd.DataFrame, idx: list[str]) -> pd.DataFrame:
    df = df.copy()
    df["slug"] = df["lnnumber"].astype(int).map(CVAP_LINES)
    ren = {"tot_est": "pop_total_est", "tot_moe": "pop_total_moe", "adu_est": "vap_est", "adu_moe": "vap_moe",
           "cit_est": "citizen_est", "cit_moe": "citizen_moe"}
    vals = [c for c in list(ren) + ["cvap_est", "cvap_moe"] if c in df]  # block-group file lacks tot/adu
    for c in vals:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    w = df.pivot_table(index=idx, columns="slug", values=["cvap_est", "cvap_moe"], aggfunc="first")
    w.columns = [f"cvap_{s}" + ("_moe" if v.endswith("moe") else "") for v, s in w.columns]
    t = df[df["lnnumber"].astype(int) == 1].set_index(idx)[[c for c in vals if c in ren]].rename(columns=ren)
    w = t.join(w)
    w["pct_cvap_hisp"] = 100 * w["cvap_hisp"] / w["cvap_total"].where(w["cvap_total"] > 0)
    w["pct_cvap_nh_white"] = 100 * w["cvap_nh_white"] / w["cvap_total"].where(w["cvap_total"] > 0)
    return w.reset_index()


def build_cvap(mcd: pd.DataFrame, bg: pd.DataFrame | None, towns: pd.DataFrame):
    mcd = mcd.copy()
    mcd["cousub_src"] = mcd["geoid"].str.split("US").str[1]
    parts = []
    for v, g in mcd.groupby("vintage"):
        parts.append(finish_keys(g, "cvap_special_tab", v, namecol="geoname"))
    L = pd.concat(parts, ignore_index=True)
    L["acs_period"] = L["vintage"].map(acs_period)
    keep = ["town_id", "cousub_geoid", "cousub_src", "vintage", "acs_period", "lnnumber", "lntitle",
            "tot_est", "tot_moe", "adu_est", "adu_moe", "cit_est", "cit_moe", "cvap_est", "cvap_moe"]
    L = L[keep].rename(columns={"cousub_src": "cousub_geoid_source"})
    for c in keep[7:]:
        L[c] = pd.to_numeric(L[c], errors="coerce")
    L["lnnumber"] = L["lnnumber"].astype(int)
    write_table(L.sort_values(["vintage", "town_id", "lnnumber"]), OUT / "cvap_municipal_long")
    W = cvap_wide(L.rename(columns={"cousub_geoid_source": "src"}), ["town_id", "vintage"])
    W = W.merge(towns[["town_id", "cousub_geoid", "town_name"]], on="town_id")
    W["acs_period"] = W["vintage"].map(acs_period)
    W = front(W, ["town_id", "cousub_geoid", "town_name", "vintage", "acs_period"])
    write_table(W.sort_values(["vintage", "town_id"]), OUT / "cvap_municipal")
    log(f"cvap_municipal: {W.shape}")
    if bg is not None:
        b = bg.assign(bg_geoid=bg["geoid"].str.split("US").str[1])
        BW = cvap_wide(b, ["bg_geoid", "vintage"])
        write_table(BW.sort_values("bg_geoid"), OUT / f"cvap_blockgroup_{ACS_LATEST}")
        log(f"cvap_blockgroup: {BW.shape}")


def build_pep(pep: pd.DataFrame, towns: pd.DataFrame):
    parts = []
    for s, g in pep.groupby("series"):
        keys = g[["cousub_geoid", "pep_name"]].drop_duplicates().rename(columns={"cousub_geoid": "cousub_src", "pep_name": "name"})
        k = resolve_towns(keys)
        qa_record("pep", s, k)
        g = g.merge(k[["cousub_src", "town_id", "cousub_geoid"]].rename(columns={"cousub_geoid": "cg"}),
                    left_on="cousub_geoid", right_on="cousub_src")
        parts.append(g)
    L = pd.concat(parts, ignore_index=True)
    L = L[L["town_id"].notna()].drop(columns=["cousub_geoid"]).rename(columns={"cg": "cousub_geoid", "cousub_src": "cousub_geoid_source"})
    L = front(L[["town_id", "cousub_geoid", "cousub_geoid_source", "pep_name", "series", "measure", "year", "population"]],
              ["town_id", "cousub_geoid"])
    write_table(L.sort_values(["series", "town_id", "measure", "year"]), OUT / "pep_municipal_long")
    # preferred annual series: 2000-2009 intercensal, 2010-2019 V2020, 2020-2025 V2025 (July 1)
    pref = L[L["measure"] == "estimate_jul1"]
    pick = (((pref["series"].str.startswith("2000")) & (pref["year"] <= 2009))
            | ((pref["series"].str.contains("2020 \\(2010")) & pref["year"].between(2010, 2019))
            | ((pref["series"].str.contains("2025")) & (pref["year"] >= 2020)))
    P = pref[pick].pivot_table(index=["town_id", "cousub_geoid"], columns="year", values="population").reset_index()
    P.columns = [f"pop_{c}" if isinstance(c, (int, np.integer)) else c for c in P.columns]
    P = P.merge(towns[["town_id", "town_name"]], on="town_id")
    write_table(front(P, ["town_id", "cousub_geoid", "town_name"]).sort_values("town_id"), OUT / "pep_municipal_annual")
    log(f"pep: long {L.shape}, annual {P.shape}")


# ----------------------------------------------------------------------------
# Variable dictionary
# ----------------------------------------------------------------------------
DESC = {
    "pop_total": ("Total population", "Total population"),
    "pop_under18": ("Population under 18 (sum of sex-by-age cells)", "Total population"),
    "pop_18_29": ("Population aged 18-29", "Total population"),
    "pop_30_44": ("Population aged 30-44", "Total population"),
    "pop_45_64": ("Population aged 45-64", "Total population"),
    "pop_65plus": ("Population aged 65+", "Total population"),
    "pop_18plus": ("Population 18+ (voting-age population) from sex-by-age cells", "Total population"),
    "median_age": ("Median age, both sexes (years)", "Total population"),
    "pop_hisp": ("Hispanic or Latino (any race)", "Total population"),
    "pop_nh_two_plus": ("Not Hispanic, two or more races", "Total population"),
    "vap_total": ("Population 18+ (total of the Hispanic-by-race table for 18+)", "Population 18 years and over"),
    "vap_hisp": ("Hispanic or Latino population 18+", "Population 18 years and over"),
    "vap_nh_two_plus": ("Not Hispanic, two or more races, 18+", "Population 18 years and over"),
    "pop_nativity_universe": ("Universe of the nativity/citizenship table", "Total population"),
    "pop_native": ("Native-born (US, PR/island areas, or abroad to US-citizen parents)", "Total population"),
    "pop_naturalized": ("Foreign-born naturalized US citizens", "Total population"),
    "pop_noncitizen": ("Foreign-born, not a US citizen", "Total population"),
    "pop_foreign_born": ("Foreign-born (naturalized + non-citizen)", "Total population"),
    "cvap_total": ("Citizen voting-age population (B29001_001, ACS 2018+ only)", "Citizens 18 years and over"),
    "cvap_b05003": ("Citizens 18+ computed from B05003 (native + naturalized, 18+, both sexes); available all vintages", "Total population"),
    "pop_25plus": ("Population 25 years and over", "Population 25 years and over"),
    "edu_lt_hs": ("25+: less than high school graduate", "Population 25 years and over"),
    "edu_hs": ("25+: high school graduate incl. equivalency (GED)", "Population 25 years and over"),
    "edu_some_college": ("25+: some college or associate degree", "Population 25 years and over"),
    "edu_ba": ("25+: bachelor's degree", "Population 25 years and over"),
    "edu_grad": ("25+: master's, professional or doctorate degree", "Population 25 years and over"),
    "edu_ba_plus": ("25+: bachelor's degree or higher", "Population 25 years and over"),
    "pov_universe": ("Population for whom poverty status is determined", "Population for whom poverty status is determined"),
    "pov_below": ("Income in past 12 months (2000: in 1999) below poverty level", "Population for whom poverty status is determined"),
    "med_hh_income": ("Median household income (nominal dollars of the survey's final year; 2000 SF3: 1999 dollars)", "Households"),
    "per_capita_income": ("Per capita income (nominal dollars of the survey's final year; 2000 SF3: 1999 dollars)", "Total population"),
    "pop_16plus": ("Population 16 years and over", "Population 16 years and over"),
    "lf_civ_employed": ("Civilian employed", "Population 16 years and over"),
    "lf_civ_unemployed": ("Civilian unemployed", "Population 16 years and over"),
    "lf_armed_forces": ("In Armed Forces", "Population 16 years and over"),
    "lf_not_in_lf": ("Not in labor force", "Population 16 years and over"),
    "lf_civilian": ("Civilian labor force (employed + unemployed)", "Population 16 years and over"),
    "lf_total": ("Labor force (civilian + armed forces)", "Population 16 years and over"),
    "occ_universe": ("Civilian employed population 16+ (occupation table total)", "Civilian employed population 16 years and over"),
    "ind_universe": ("Civilian employed population 16+ (industry table total)", "Civilian employed population 16 years and over"),
    "workers_16plus": ("Workers 16+ (means of transportation table total)", "Workers 16 years and over"),
    "commute_drove_alone": ("Car, truck or van - drove alone", "Workers 16 years and over"),
    "commute_carpool": ("Car, truck or van - carpooled", "Workers 16 years and over"),
    "commute_transit": ("Public transportation (ACS: excl. taxicab)", "Workers 16 years and over"),
    "commute_walked": ("Walked", "Workers 16 years and over"),
    "commute_bicycle": ("Bicycle", "Workers 16 years and over"),
    "commute_wfh": ("Worked at/from home", "Workers 16 years and over"),
    "housing_units": ("Total housing units", "Housing units"),
    "hu_occupied": ("Occupied housing units (= households)", "Housing units"),
    "hu_vacant": ("Vacant housing units", "Housing units"),
    "hu_occupied_tenure": ("Occupied housing units (tenure table total)", "Occupied housing units"),
    "hu_owner_occ": ("Owner-occupied housing units", "Occupied housing units"),
    "hu_renter_occ": ("Renter-occupied housing units", "Occupied housing units"),
    "med_home_value": ("Median value, owner-occupied housing units (nominal dollars; 2000 SF3 H85: all owner-occupied units)", "Owner-occupied housing units"),
    "gq_total": ("Population in group quarters", "Population in group quarters"),
    "gq_institutional": ("Institutionalized GQ population", "Population in group quarters"),
    "gq_noninstitutional": ("Noninstitutionalized GQ population", "Population in group quarters"),
    "gq_correctional": ("Correctional facilities (2010/2020: adult + juvenile; 2000: 'correctional institutions')", "Population in group quarters"),
    "gq_college": ("College/university student housing (2000: college dormitories)", "Population in group quarters"),
    "gq_military": ("Military quarters", "Population in group quarters"),
}
for _l, _s in RACE.items():
    DESC[f"pop_nh_{_s}"] = (f"Not Hispanic or Latino, {_l}", "Total population")
    DESC[f"vap_nh_{_s}"] = (f"Not Hispanic or Latino, {_l}, 18+", "Population 18 years and over")
for _k, _n in OCC:
    DESC[_n] = (f"Occupation major group '{_k}...' (male + female)", "Civilian employed population 16 years and over")
for _k, _n in IND:
    DESC[_n] = (f"Industry sector '{_k}...' (male + female)", "Civilian employed population 16 years and over")


def build_dictionary():
    U = pd.DataFrame(USED)
    rows = []
    for (prod, col), g in U.groupby(["product", "column"]):
        spans = []
        for codes, gg in g.groupby("codes", sort=False):
            vs = sorted(gg["vintage"].astype(str))
            spans.append(f"[{vs[0]}" + (f"-{vs[-1]}" if len(vs) > 1 else "") + f"] {codes}")
        tables = sorted({c.rsplit("_", 1)[0] for cs in g["codes"] for c in cs.split("+")})
        d = DESC.get(col, ("", ""))
        rows.append({"product": prod, "column": col, "kind": "count/sum" if col not in ("median_age", "med_hh_income", "per_capita_income", "med_home_value") else "median/statistic",
                     "description": d[0], "universe": d[1], "tables": " ".join(tables),
                     "vintages": " ".join(sorted(set(g["vintage"].astype(str)))),
                     "source_cells_by_vintage": " | ".join(spans),
                     "moe_column": f"{col}_moe" if prod.startswith("acs5") else ""})
    for pc, num, den in PCTS:
        rows.append({"product": "all", "column": pc, "kind": "percent (0-100)",
                     "description": f"100 * {num} / {den}", "universe": DESC.get(den, ("", ""))[1],
                     "tables": "", "vintages": "", "source_cells_by_vintage": f"{num} / {den}",
                     "moe_column": f"{pc}_moe (ACS only; Census proportion formula, ratio formula when radicand < 0)"})
    extra = [
        ("pop_density_sqmi_aland2020", "Population per square mile of 2020 land area (crosswalk aland_sqmi_2020)"),
        ("pop_density_sqmi_census_area", "Decennial only: population per sq mi of contemporaneous land area (2000 SF1 geoheader AREALAND; 2010 Gazetteer ALAND_SQMI; 2020 TIGER/crosswalk)"),
        ("aland_sqmi_census", "Decennial only: land area (sq mi) of the census year"),
    ]
    for c, d in extra:
        rows.append({"product": "all", "column": c, "kind": "derived", "description": d})
    cv = [("cvap_<group>", "CVAP special tabulation estimate for line group (total, hisp, nh_white, nh_black, nh_asian, nh_aian, nh_nhpi, nh_aian_white, nh_asian_white, nh_black_white, nh_aian_black, nh_other_multi, nh_total)"),
          ("cvap_<group>_moe", "MOE (90%) of the CVAP estimate"),
          ("pop_total_est/vap_est/citizen_est", "CVAP special tab line 1: total population, voting-age population (18+), citizens (all ages)")]
    for c, d in cv:
        rows.append({"product": "cvap_special_tab", "column": c, "kind": "count", "description": d,
                     "universe": "", "tables": "CVAP special tabulation (lnnumber 1-13)"})
    D = pd.DataFrame(rows)
    write_table(D, OUT / "census_variable_dictionary")
    return D


def build_labels(acs_meta: pd.DataFrame, dec: dict):
    a = acs_meta.assign(product="acs5")[["product", "vintage", "table", "variable", "label", "concept", "universe"]]
    parts = [a]
    for key, year, ds in (("2000sf1", 2000, "sf1"), ("2000sf3", 2000, "sf3"), ("2010", 2010, "sf1"), ("dhc", 2020, "dhc")):
        v = dec[key][2]
        parts.append(v.assign(product=f"dec{year}_{ds}", vintage=year)[["product", "vintage", "table", "variable", "label", "concept", "universe", "api_code"]])
    plv = dec["pl"][1]
    plv = plv[plv["table"].isin(DEC_TABLES[(2020, "pl")])]
    parts.append(plv.assign(product="dec2020_pl", vintage=2020)[["product", "vintage", "table", "variable", "label", "concept", "universe", "api_code"]])
    L = pd.concat(parts, ignore_index=True)
    write_table(L, OUT / "census_variable_labels")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    towns = load_towns()
    long, bg, meta = acs_all()
    dec = {"2000sf1": dec2000("sf1"), "2000sf3": dec2000("sf3"), "2010": dec2010(),
           "pl": dec2020_pl(), "dhc": dec2020_dhc()}
    mcd, cbg = cvap_all()
    pep = pep_all()
    build_acs(long, bg, meta, towns)
    build_decennial(dec, towns)
    build_cvap(mcd, cbg, towns)
    build_pep(pep, towns)
    build_dictionary()
    build_labels(meta, dec)
    qa = pd.DataFrame(QA)
    qa["vintage"] = qa["vintage"].astype(str)
    write_table(qa, OUT / "census_qa")
    log(qa[["product", "vintage", "n_cousub_rows", "n_not_defined_00000", "n_towns_matched",
            "n_matched_by_name", "missing_town_ids"]].to_string())


if __name__ == "__main__":
    main()
