"""MIT Election Data and Science Lab (MEDSL) returns -- Massachusetts subsets.

Sources: Harvard Dataverse (api/access/datafile/<id>) where the file is openly
downloadable, otherwise the MEDSL GitHub copy (several Dataverse files are
behind a Dataverse "guestbook" form, which this script does not submit; see
docs/sources/medsl.md).

Raw       -> data/raw/medsl/<dataset>/...
Processed -> data/processed/medsl/
Run:  uv run python scripts/fetch_medsl.py   (idempotent)
"""
from __future__ import annotations

import csv
import io
import json
import zipfile
from pathlib import Path

import pandas as pd

from common import PROCESSED, RAW, SESSION, attach_town_id, download, sha256, write_table

SRC = "medsl"
RAWD = RAW / SRC
OUT = PROCESSED / SRC
DV = "https://dataverse.harvard.edu/api/access/datafile/{}?format=original"
GH = "https://raw.githubusercontent.com/MEDSL/{repo}/{sha}/{path}"

# Commit SHAs pinned for GitHub-hosted files (resolved 2026-12-10)
SHA = {
    "2018-elections-official": "42055b11dcd5477bc125cdec5a18fbcc60fb6bed",
    # last commit before the 2020 state files were removed in favour of Dataverse
    "2020-elections-official": "ad22f37e3f1e3355f078ba5a1efce6c221333ef1",
    "official-precinct-returns": "5965d5e572dfb9affaf8b295e6ddee94773a6cf8",
    "primary-precinct-returns": "ad791b6359cfbabd9ee15f2c2e5e96fb47653aa2",
    "county-returns": None,  # filled at run time (see resolve_sha)
}

# key: (dest relative to RAWD, url, doi, note)
FILES = {
    # --- statewide (national files, small; kept whole) --------------------
    "president_state": ("president_1976_2024/1976-2024-president.csv", DV.format(13887042), "10.7910/DVN/42MVDX"),
    "president_state_codebook": ("president_1976_2024/codebook-us-president-1976-2020.md", DV.format(7241480), "10.7910/DVN/42MVDX"),
    "president_state_sources": ("president_1976_2024/sources-president.csv", DV.format(4304791), "10.7910/DVN/42MVDX"),
    "senate_state": ("senate_1976_2024/1976-2024-senate-state.csv", DV.format(13887039), "10.7910/DVN/PEJ5QU"),
    "senate_state_codebook": ("senate_1976_2024/codebook-us-senate-1976-2024.md", DV.format(6708560), "10.7910/DVN/PEJ5QU"),
    "senate_state_sources": ("senate_1976_2024/sources-senate.csv", DV.format(4304792), "10.7910/DVN/PEJ5QU"),
    # --- county presidential: Dataverse VOQCHQ is guestbook-gated; GitHub copy
    #     covers 2000-2016 only (superseded MEDSL release) --------------------
    "county_pres_github": ("countypres_2000_2016_github/countypres_2000-2016.csv", None, "10.7910/DVN/VOQCHQ"),
    # --- precinct generals ------------------------------------------------
    "precinct_2016_president": ("precinct_2016/2016-precinct-president.zip",
                                GH.format(repo="official-precinct-returns", sha=SHA["official-precinct-returns"],
                                          path="2016-precinct-president/2016-precinct-president.zip"), "10.7910/DVN/LYWX3D"),
    "precinct_2016_senate": ("precinct_2016/2016-precinct-senate.zip",
                             GH.format(repo="official-precinct-returns", sha=SHA["official-precinct-returns"],
                                       path="2016-precinct-senate/2016-precinct-senate.zip"), "10.7910/DVN/NLTQAD"),
    "precinct_2016_state": ("precinct_2016/2016-precinct-state.zip",
                            GH.format(repo="official-precinct-returns", sha=SHA["official-precinct-returns"],
                                      path="2016-precinct-state/2016-precinct-state.zip"), "10.7910/DVN/GSZG1O"),
    # Dataverse house file (v12.0, replaced 2022) is open; 254 MB -> MA extract only
    "precinct_2016_house": ("precinct_2016/2016-precinct-house.tab", DV.format(6412765), "10.7910/DVN/PSKDUJ"),
    "precinct_2016_codebook": ("precinct_2016/codebook-2016-precinct-president.md", DV.format(3345330), "10.7910/DVN/LYWX3D"),
    "precinct_2016_coverage": ("precinct_2016/coverage-notes-2016-precinct-president.md", DV.format(3345329), "10.7910/DVN/LYWX3D"),
    "precinct_2018_ma": ("precinct_2018/2018-ma-precinct-general.zip",
                         GH.format(repo="2018-elections-official", sha=SHA["2018-elections-official"],
                                   path="individual_states/2018-ma-precinct-general.zip"), "10.7910/DVN/NVQYMG"),
    "precinct_2018_codebook": ("precinct_2018/codebook.md", DV.format(6692626), "10.7910/DVN/IVIXLK"),
    "precinct_2020_ma": ("precinct_2020/2020-ma-precinct-general.zip",
                         GH.format(repo="2020-elections-official", sha=SHA["2020-elections-official"],
                                   path="individual_states/2020-ma-precinct-general.zip"), "10.7910/DVN/NT66Z3"),
    "precinct_2020_codebook": ("precinct_2020/2020-precincts-codebook.md",
                                     GH.format(repo="2020-elections-official", sha="a450bb45da90cda13a8e8ce2556c3a1d90dce324",
                                         path="2020-precincts-codebook.md"), "10.7910/DVN/NT66Z3"),
    "precinct_2022_ma": ("precinct_2022/ma22_cleaned.csv", DV.format(10855170), "10.7910/DVN/UYQIEP"),
    "precinct_2022_codebook": ("precinct_2022/codebook.md", DV.format(10855126), "10.7910/DVN/OAARCY"),
    "precinct_2024_ma": ("precinct_2024/2024-ma-precinct-general.csv", DV.format(13731133), "10.7910/DVN/NYTPDU"),
    "precinct_2024_codebook": ("precinct_2024/2024-precincts-codebook.md", DV.format(13730900), "10.7910/DVN/XDJYKC"),
    # --- precinct primaries (GitHub only; no Dataverse deposit) ----------
    "primary_2016_2018_ma": ("primary_precinct_2016_2018/MA_precinct_primary.csv.zip",
                             GH.format(repo="primary-precinct-returns", sha=SHA["primary-precinct-returns"],
                                       path="MA/MA_precinct_primary.csv.zip"), None),
    "primary_readme": ("primary_precinct_2016_2018/README.md",
                       GH.format(repo="primary-precinct-returns", sha=SHA["primary-precinct-returns"],
                                 path="README.md"), None),
}

# Dataverse dataset DOIs whose metadata (version, citation) we record
DATASETS = ["42MVDX", "PEJ5QU", "VOQCHQ", "LYWX3D", "NLTQAD", "PSKDUJ", "GSZG1O",
            "NVQYMG", "NT66Z3", "UYQIEP", "NYTPDU"]
BIG_NATIONAL = {"precinct_2016_house"}  # MA extract kept, national file deleted


def resolve_sha(repo: str, branch: str = "master") -> str:
    r = SESSION.get(f"https://api.github.com/repos/MEDSL/{repo}/commits/{branch}", timeout=60)
    r.raise_for_status()
    return r.json()["sha"]


def dataset_meta():
    """Record Dataverse version / citation metadata for every dataset used."""
    meta = {}
    for d in DATASETS:
        url = f"https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/{d}"
        r = SESSION.get(url, timeout=60)
        r.raise_for_status()
        lv = r.json()["data"]["latestVersion"]
        f = {x["typeName"]: x["value"] for x in lv["metadataBlocks"]["citation"]["fields"]}
        meta[d] = {
            "doi": f"10.7910/DVN/{d}",
            "title": f.get("title"),
            "authors": [a["authorName"]["value"] for a in f.get("author", [])],
            "version": f"{lv['versionNumber']}.{lv['versionMinorNumber']}",
            "release_time": lv.get("releaseTime"),
            "publication_date": r.json()["data"].get("publicationDate"),
            "publisher": "Harvard Dataverse",
            "license": (lv.get("license") or {}).get("name"),
            "files": [{"id": x["dataFile"]["id"],
                       "name": x["dataFile"].get("originalFileName", x["dataFile"]["filename"]),
                       "restricted": x.get("restricted", False)} for x in lv["files"]
                      if any(s in x["dataFile"].get("originalFileName", x["dataFile"]["filename"]).lower()
                             for s in ("-ma-", "ma22", "precinct-", "president", "senate", "countypres", "codebook"))],
        }
    RAWD.mkdir(parents=True, exist_ok=True)
    (RAWD / "dataverse_dataset_metadata.json").write_text(json.dumps(meta, indent=2))
    return meta


def fetch():
    sha = SHA["county-returns"] or resolve_sha("county-returns")
    SHA["county-returns"] = sha
    paths = {}
    for k, (rel, url, _doi) in FILES.items():
        if k == "county_pres_github":
            url = GH.format(repo="county-returns", sha=sha, path="countypres_2000-2016.csv")
        dest = RAWD / rel
        if k in BIG_NATIONAL:
            ext = dest.with_name(dest.stem + "_MA.csv")
            if not ext.exists():
                p = download(url, dest, SRC, min_bytes=10_000_000, timeout=900)
                if p:
                    full_sha = sha256(p)
                    # despite the .tab extension the file is comma-separated
                    df = pd.concat(c.loc[c["state_postal"] == "MA"] for c in
                                   pd.read_csv(p, dtype=str, chunksize=500_000))
                    df.to_csv(ext, index=False)
                    (ext.with_suffix(".source.json")).write_text(json.dumps(
                        {"url": url, "original_file": dest.name, "original_bytes": p.stat().st_size,
                         "original_sha256": full_sha, "filter": "state_postal == 'MA'"}, indent=2))
                    p.unlink()
            paths[k] = ext
            continue
        paths[k] = download(url, dest, SRC, min_bytes=100, timeout=600)
    return paths


# ---------------------------------------------------------------------------
# processing
def read_zip_csv(p: Path, **kw) -> pd.DataFrame:
    with zipfile.ZipFile(p) as z:
        names = [n for n in z.namelist() if n.lower().endswith((".csv", ".tab", ".txt")) and "__MACOSX" not in n]
        frames = []
        for n in names:
            with z.open(n) as f:
                frames.append(pd.read_csv(f, dtype=str, low_memory=False, **kw))
        return pd.concat(frames, ignore_index=True)


def read_zip_ma(p: Path, col: str = "state_postal") -> pd.DataFrame:
    """Stream a national CSV inside a zip, keeping MA rows only."""
    with zipfile.ZipFile(p) as z:
        n = next(n for n in z.namelist() if n.lower().endswith(".csv") and "__MACOSX" not in n)
        with z.open(n) as f:
            return pd.concat(c.loc[c[col] == "MA"] for c in pd.read_csv(f, dtype=str, chunksize=500_000,
                                                                        encoding_errors="replace"))


def to_num(df, cols):
    for c in cols:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def town_from_precinct(s: pd.Series) -> pd.Series:
    """MEDSL MA precinct labels look like 'TOWN - WARD 1 - PCT 2' / 'TOWN PCT 1'."""
    t = s.astype(str).str.upper().str.replace(r"\s+-\s+(WARD|PCT|PRECINCT|W\b).*$", "", regex=True)
    t = t.str.replace(r"\s+(WARD|PCT|PRECINCT)\s+\S+.*$", "", regex=True)
    return t.str.strip()


def add_town(df, col, label, unmatched):
    df, miss = attach_town_id(df, col)
    if miss:
        unmatched[label] = sorted(map(str, miss))
    df["town_id"] = df["town_id"].astype("Int64")
    return df


def process(paths):
    OUT.mkdir(parents=True, exist_ok=True)
    unmatched, summary = {}, {}

    # statewide president / senate ----------------------------------------
    p = pd.read_csv(paths["president_state"], dtype={"state_fips": str})
    p = p.loc[p["state_po"] == "MA"]
    write_table(p, OUT / "ma_president_state_1976_2024")
    summary["ma_president_state_1976_2024"] = (len(p), f"{p.year.min()}-{p.year.max()}")
    s = pd.read_csv(paths["senate_state"], dtype={"state_fips": str})
    s = s.loc[s["state_po"] == "MA"]
    write_table(s, OUT / "ma_senate_state_1976_2024")
    summary["ma_senate_state_1976_2024"] = (len(s), f"{s.year.min()}-{s.year.max()}")

    # county presidential (GitHub 2000-2016 fallback) ----------------------
    if paths.get("county_pres_github"):
        c = pd.read_csv(paths["county_pres_github"], dtype={"FIPS": str})
        c = c.loc[c["state_po"] == "MA"]
        write_table(c, OUT / "ma_county_president_2000_2016")
        summary["ma_county_president_2000_2016"] = (len(c), f"{c.year.min()}-{c.year.max()}")

    # precinct generals ----------------------------------------------------
    frames = []
    # 2016 (national per-office files; differing schema)
    for k in ("precinct_2016_president", "precinct_2016_senate", "precinct_2016_state"):
        if paths.get(k):
            d = read_zip_ma(paths[k])
            frames.append(d.assign(_file=Path(paths[k]).name))
    if paths.get("precinct_2016_house") and Path(paths["precinct_2016_house"]).exists():
        d = pd.read_csv(paths["precinct_2016_house"], dtype=str)
        frames.append(d.assign(_file="2016-precinct-house.tab (MA extract)"))
    if frames:
        d16 = pd.concat(frames, ignore_index=True)
        d16.to_csv(RAWD / "precinct_2016" / "2016-precinct-all-offices_MA.csv", index=False)
        g16 = pd.DataFrame({
            "year": 2016, "stage": d16["stage"].str.upper(), "special": d16["special"],
            "office": d16["office"].str.upper(), "district": d16["district"],
            "county_name": d16["county_name"], "county_fips": d16["county_fips"].str.replace(".0", "", regex=False),
            "jurisdiction": d16["jurisdiction"],
            "precinct": d16["precinct"], "candidate": d16["candidate"],
            "party_detailed": d16["party"], "writein": d16["writein"], "mode": d16["mode"],
            "votes": d16["votes"], "source_file": d16["_file"],
        })
        frames = [g16]
    for k, yr in (("precinct_2018_ma", 2018), ("precinct_2020_ma", 2020),
                  ("precinct_2022_ma", 2022), ("precinct_2024_ma", 2024)):
        pth = paths.get(k)
        if not pth:
            continue
        d = read_zip_csv(pth) if str(pth).endswith(".zip") else pd.read_csv(pth, dtype=str, low_memory=False)
        d = d.loc[d["state_po"].fillna("MA") == "MA"] if "state_po" in d else d
        d = d.rename(columns={"jurisdiction_name": "jurisdiction"})
        keep = ["stage", "special", "office", "district", "county_name", "county_fips", "jurisdiction", "jurisdiction_fips",
                "precinct", "candidate", "party_detailed", "party_simplified", "writein", "mode",
                "votes", "magnitude", "dataverse", "readme_check", "date"]
        d = d[[c for c in keep if c in d]].assign(year=yr, source_file=Path(pth).name)
        frames.append(d)
    gen = pd.concat(frames, ignore_index=True)
    gen = to_num(gen, ["votes", "magnitude"])
    # 2016-2022: `jurisdiction` is the city/town. 2024: `jurisdiction_name` holds the
    # COUNTY name, so the town is taken from the precinct label 'TOWN_wardX_precinctY'.
    gen["town_name_src"] = gen["jurisdiction"]
    ward = gen["precinct"].str.contains("_ward", na=False)
    gen.loc[ward, "town_name_src"] = gen.loc[ward, "precinct"].str.replace(r"_ward.*$", "", regex=True).str.replace("_", " ")
    gen.loc[gen["town_name_src"].isna(), "town_name_src"] = town_from_precinct(gen["precinct"])
    gen = add_town(gen, "town_name_src", "precinct_general", unmatched)
    cols = ["year", "stage", "special", "date", "office", "district", "county_name", "county_fips",
            "jurisdiction", "jurisdiction_fips",
            "town_name_src", "town_id", "cousub_geoid", "precinct", "candidate", "party_detailed",
            "party_simplified", "writein", "mode", "votes", "magnitude", "dataverse", "readme_check", "source_file"]
    gen = gen[[c for c in cols if c in gen]]
    for c in gen.columns:
        if gen[c].dtype == object:
            gen[c] = gen[c].astype("string")
    write_table(gen, OUT / "ma_precinct_general_2016_2024")
    summary["ma_precinct_general_2016_2024"] = (len(gen), sorted(gen.year.unique().tolist()))

    # precinct primaries -----------------------------------------------------
    if paths.get("primary_2016_2018_ma"):
        pr = read_zip_csv(paths["primary_2016_2018_ma"])
        pr = to_num(pr, ["votes", "year"])
        pr = pr.drop(columns=[c for c in ("votes_",) if c in pr and pr[c].isna().all()])
        pr["town_name_src"] = pr["jurisdiction_name"]
        if pr["town_name_src"].isna().any():
            pr.loc[pr["town_name_src"].isna(), "town_name_src"] = town_from_precinct(pr["precinct"])
        pr = add_town(pr, "town_name_src", "precinct_primary", unmatched)
        for c in pr.columns:
            if pr[c].dtype == object:
                pr[c] = pr[c].astype("string")
        write_table(pr, OUT / "ma_precinct_primary_2016_2018")
        summary["ma_precinct_primary_2016_2018"] = (len(pr), sorted(pr["year"].dropna().unique().tolist()))

    (OUT / "_unmatched_towns.json").write_text(json.dumps(unmatched, indent=2))
    (OUT / "_summary.json").write_text(json.dumps({k: [v[0], str(v[1])] for k, v in summary.items()}, indent=2))
    print(json.dumps({k: [v[0], str(v[1])] for k, v in summary.items()}, indent=2))
    print("unmatched:", {k: len(v) for k, v in unmatched.items()})


if __name__ == "__main__":
    dataset_meta()
    paths = fetch()
    (RAWD / "github_commits.json").write_text(json.dumps(SHA, indent=2))
    process(paths)
