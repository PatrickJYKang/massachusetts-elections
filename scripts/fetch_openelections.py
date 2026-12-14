"""OpenElections Massachusetts (github.com/openelections/openelections-data-ma).

Downloads every CSV (and validation notes) for 2000-2026 at a pinned commit via
the GitHub tree API + raw.githubusercontent.com (no git clone), then builds a
combined tidy precinct table of statewide offices and U.S. House (primaries and
generals) with town_id attached.

Raw       -> data/raw/openelections/<commit>/<year>/...
Processed -> data/processed/openelections/
Run:  uv run python scripts/fetch_openelections.py [--sha <commit>]
(idempotent; by default re-uses the commit recorded in raw/openelections/commit.json)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

from common import PROCESSED, RAW, SESSION, attach_town_id, download, load_towns, norm_town, write_table

SRC = "openelections"
REPO = "openelections/openelections-data-ma"
RAWD = RAW / SRC
OUT = PROCESSED / SRC
YEARS = range(2000, 2027)

OFFICE_MAP = {  # normalised office label -> canonical
    "PRESIDENT": "President", "US PRESIDENT": "President", "PRESIDENTIAL PREFERENCE": "President",
    "PRESIDENT AND VICE PRESIDENT": "President", "ELECTORS OF PRESIDENT AND VICE PRESIDENT": "President",
    "U S SENATE": "U.S. Senate", "US SENATE": "U.S. Senate", "SENATOR IN CONGRESS": "U.S. Senate",
    "UNITED STATES SENATE": "U.S. Senate", "U S SENATOR": "U.S. Senate",
    "U S HOUSE": "U.S. House", "US HOUSE": "U.S. House", "REPRESENTATIVE IN CONGRESS": "U.S. House",
    "UNITED STATES HOUSE OF REPRESENTATIVES": "U.S. House",
    "GOVERNOR": "Governor", "GOVERNOR AND LIEUTENANT GOVERNOR": "Governor",
    "LIEUTENANT GOVERNOR": "Lieutenant Governor", "LT GOVERNOR": "Lieutenant Governor",
    "ATTORNEY GENERAL": "Attorney General",
    "SECRETARY OF STATE": "Secretary of the Commonwealth", "SECRETARY OF THE COMMONWEALTH": "Secretary of the Commonwealth",
    "SECRETARY": "Secretary of the Commonwealth",
    "TREASURER": "Treasurer", "STATE TREASURER": "Treasurer", "TREASURER AND RECEIVER GENERAL": "Treasurer",
    "AUDITOR": "Auditor", "STATE AUDITOR": "Auditor",
    "CONGRESS 1": "U.S. House",  # 2012 general: district-1 rows labelled 'Congress 1'
}

# 2016 general: per-town precinct files and a town-summary file (labelled
# 'county') contributed separately; they duplicate towns already in the
# statewide precinct file, so they are downloaded but not combined.
SUPPLEMENTARY = re.compile(r"2016/20161108__ma__general(__(?!precinct)[a-z]+__precinct)?\.csv$")

# Town-name variants seen in OpenElections that common.ALIASES does not cover
# (applied here before attach_town_id; candidates for common.ALIASES).
LOCAL_ALIASES = {}

def candidate_type(c) -> str:
    k = " ".join(re.sub(r"[^A-Z ]", " ", str(c).upper()).split())
    if k in ("TOTAL VOTES CAST", "TOTAL VOTES", "TOTAL"):
        return "total_votes_cast"
    if k in ("BLANK", "BLANKS", "BLANK VOTES"):
        return "blank"
    if k in ("ALL OTHERS", "ALL OTHER VOTES", "SCATTERING", "OTHERS"):
        return "all_others"
    if k.startswith("WRITE IN"):
        return "write_in"
    if k in ("NO PREFERENCE",):
        return "no_preference"
    return "candidate"


def norm_office(s: str) -> str | None:
    k = re.sub(r"[^A-Z ]", " ", str(s).upper())
    k = re.sub(r"\s+", " ", k).strip()
    return OFFICE_MAP.get(k)


def resolve_commit(sha: str | None) -> str:
    rec = RAWD / "commit.json"
    if sha is None and rec.exists():
        return json.loads(rec.read_text())["sha"]
    if sha is None:
        r = SESSION.get(f"https://api.github.com/repos/{REPO}/commits/master", timeout=60)
        r.raise_for_status()
        sha = r.json()["sha"]
    return sha


def fetch(sha: str) -> list[Path]:
    r = SESSION.get(f"https://api.github.com/repos/{REPO}/git/trees/{sha}?recursive=1", timeout=60)
    r.raise_for_status()
    tree = r.json()
    assert not tree.get("truncated")
    RAWD.mkdir(parents=True, exist_ok=True)
    (RAWD / "commit.json").write_text(json.dumps({"repo": REPO, "sha": sha, "tree": tree["tree"]}, indent=1))
    out = []
    for t in tree["tree"]:
        p = t["path"]
        if t["type"] != "blob":
            continue
        top = p.split("/")[0]
        if not ((top.isdigit() and int(top) in YEARS) or p in ("README.md",)):
            continue
        dest = RAWD / sha[:12] / p
        got = download(f"https://raw.githubusercontent.com/{REPO}/{sha}/{p}", dest, SRC, min_bytes=1)
        if got and dest.suffix == ".csv":
            if got.stat().st_size != t["size"]:
                print("SIZE MISMATCH", p, got.stat().st_size, t["size"])
            out.append(got)
    return out


_TOWNS = None


def town_prefix(label: str):
    global _TOWNS
    if _TOWNS is None:
        _TOWNS = set(load_towns()["town_name"].map(norm_town))
    toks = str(label).split()
    for i in range(len(toks), 0, -1):
        cand = " ".join(toks[:i])
        if norm_town(cand) in _TOWNS:
            return cand
        c2 = re.sub(r"\d+$", "", cand).strip()
        if c2 and norm_town(c2) in _TOWNS:
            return c2
    return None


def parse_name(p: Path) -> dict:
    parts = p.stem.split("__")
    d = {"election_date": pd.to_datetime(parts[0]).date().isoformat(), "file": f"{p.parent.name}/{p.name}"}
    rest = parts[2:]
    d["special"] = "special" in rest
    d["stage"] = "primary" if "primary" in rest else "general"
    d["presidential_primary"] = "president" in rest and d["stage"] == "primary"
    d["file_geo"] = "precinct" if "precinct" in rest else "town"
    return d


def load(paths: list[Path]):
    frames, inventory = [], []
    for p in sorted(paths):
        meta = parse_name(p)
        df = pd.read_csv(p, dtype=str, keep_default_na=False, na_values=[""], encoding_errors="replace")
        df.columns = [c.strip().lower() for c in df.columns]
        sup = bool(SUPPLEMENTARY.search(meta["file"]))
        inventory.append({**meta, "rows": len(df), "columns": "|".join(df.columns),
                          "included_in_combined": not sup})
        if sup:
            continue
        df["office_std"] = df["office"].map(norm_office) if "office" in df else None
        keep = df.loc[df["office_std"].notna()].copy()
        if meta["file"] == "2010/20101102__ma__general__precinct.csv":
            # no U.S. Senate contest on 2010-11-02: these rows are an exact copy of the
            # 2010-01-19 special-election file (verified 2026-12-10) -> dropped
            keep = keep.loc[keep["office_std"] != "U.S. Senate"]
        for k, v in meta.items():
            keep[k] = v
        frames.append(keep)
    return pd.concat(frames, ignore_index=True), pd.DataFrame(inventory)


def tidy(df: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    for c in ("town", "county", "precinct", "ward", "district", "party", "candidate", "votes"):
        if c not in df:
            df[c] = pd.NA
    df["votes_num"] = pd.to_numeric(df["votes"].str.replace(",", "", regex=False), errors="coerce")
    # town level rows in the 2016 town-only file have no precinct
    df["geo_level"] = "precinct"
    df.loc[df["precinct"].isna() & df["town"].notna(), "geo_level"] = "town"
    df.loc[df["precinct"].isna() & df["town"].isna(), "geo_level"] = "county"  # 2012 county subtotals
    df.loc[df["town"].fillna("").str.upper().str.startswith("TOTAL"), "geo_level"] = "state"  # statewide total rows
    df["town_src"] = df["town"]
    # 2012 general: town is blank for ~97% of rows; precinct is 'Town W1P2',
    # 'Town 3', 'Town A', 'Hanover3' -> take the longest token prefix that is a town.
    m = df["town_src"].isna() & df["precinct"].notna()
    df.loc[m, "town_src"] = df.loc[m, "precinct"].map(town_prefix)
    df["town_src"] = df["town_src"].map(lambda x: LOCAL_ALIASES.get(str(x).strip(), x) if pd.notna(x) else x)
    df["candidate_type"] = df["candidate"].map(candidate_type)
    # rows that are totals over precincts (precinct label 'Total', 'TOTALS', 'Grand Total')
    df["is_precinct_total_row"] = df["precinct"].fillna("").str.upper().str.contains("TOTAL")
    df.loc[df["geo_level"].isin(["state", "county"]), "town_src"] = pd.NA
    df, miss = attach_town_id(df, "town_src")
    miss = [x for x in miss if pd.notna(x)]
    df["town_id"] = df["town_id"].astype("Int64")
    df["year"] = df["election_date"].str[:4].astype(int)
    cols = ["year", "election_date", "stage", "special", "presidential_primary", "office_std", "office",
            "district", "party", "candidate", "votes", "votes_num", "county", "town", "ward", "precinct",
            "town_src", "town_id", "cousub_geoid", "geo_level", "candidate_type", "is_precinct_total_row", "file", "file_geo"]
    extra = [c for c in df.columns if c not in cols and c not in ("office_std",)]
    out = df[cols + extra]
    for c in out.columns:
        if out[c].dtype == object:
            out[c] = out[c].astype("string")
    return out, miss


def main():
    sha = None
    if "--sha" in sys.argv:
        sha = sys.argv[sys.argv.index("--sha") + 1]
    sha = resolve_commit(sha)
    paths = fetch(sha)
    df, inv = load(paths)
    OUT.mkdir(parents=True, exist_ok=True)
    write_table(inv, OUT / "file_inventory")
    tidy_df, miss = tidy(df)
    write_table(tidy_df, OUT / "ma_statewide_ushouse_precinct_2000_2024")
    cov = (tidy_df.groupby(["year", "election_date", "stage", "office_std", "geo_level"], dropna=False)
           .agg(rows=("votes", "size"), towns=("town_id", "nunique"),
                precincts=("precinct", lambda s: s.dropna().nunique()),
                votes=("votes_num", "sum"))
           .reset_index())
    write_table(cov, OUT / "coverage_by_year_office")
    (OUT / "_unmatched_towns.json").write_text(json.dumps(sorted(map(str, miss)), indent=1))
    print("commit", sha, "rows", len(tidy_df), "unmatched", miss)


if __name__ == "__main__":
    main()
