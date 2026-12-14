"""Scan data/processed and data/raw/_manifest.csv and write the dataset inventory:
  docs/DATA_INVENTORY.csv  one row per processed file (rows, columns, size, key columns, year span)
  docs/RAW_INVENTORY.csv   per raw source: files, bytes, failed downloads

Run:  uv run python scripts/build_inventory.py
"""
from __future__ import annotations

import json

import pandas as pd

from common import MANIFEST, PROCESSED, REFERENCE, ROOT

KEYS = ["town_id", "cousub_geoid", "precinct_key", "election_id", "question_id", "icpsr", "congress", "geoid", "GEOID"]
YEARCOLS = ["year", "vintage", "congress", "as_of_date", "date", "election_date"]


def describe(path):
    rel = path.relative_to(ROOT)
    try:
        if path.suffix == ".parquet":
            df = pd.read_parquet(path)
        elif path.name.endswith(".csv.gz") or path.suffix == ".csv":
            if any(path.with_name(path.name.replace(".csv.gz", "").replace(".csv", "") + ".parquet").exists() for _ in [0]):
                return None  # described via its parquet twin
            df = pd.read_csv(path, low_memory=False)
        elif path.suffix == ".geojson":
            gj = json.loads(path.read_text())
            props = gj["features"][0]["properties"] if gj["features"] else {}
            return dict(path=str(rel), format="GeoJSON", rows=len(gj["features"]), n_columns=len(props) + 1,
                        columns="; ".join(list(props)[:40]), key_columns="; ".join(k for k in KEYS if k in props),
                        span="", size_mb=round(path.stat().st_size / 1e6, 2))
        else:
            return None
    except Exception as e:
        return dict(path=str(rel), format=path.suffix, rows=None, columns=f"unreadable: {e}")
    span = ""
    for c in YEARCOLS:
        if c in df.columns:
            v = df[c].dropna().astype(str)
            if len(v):
                span = f"{c}: {v.min()} – {v.max()}"
                break
    fmt = "Parquet (+CSV)" if path.suffix == ".parquet" and (path.with_suffix(".csv").exists() or path.with_name(path.stem + ".csv.gz").exists()) else path.suffix.lstrip(".").upper()
    return dict(path=str(rel), format=fmt, rows=len(df), n_columns=df.shape[1],
                columns="; ".join(map(str, df.columns[:40])) + (" …" if df.shape[1] > 40 else ""),
                key_columns="; ".join(k for k in KEYS if k in df.columns), span=span,
                size_mb=round(path.stat().st_size / 1e6, 2))


def main():
    rows = []
    for base in (REFERENCE, PROCESSED):
        for p in sorted(base.rglob("*")):
            if p.is_file() and "/wide/" not in str(p) and "/ifv_text/" not in str(p):
                d = describe(p)
                if d:
                    d["domain"] = "reference" if base == REFERENCE else p.relative_to(PROCESSED).parts[0]
                    rows.append(d)
    wide = list((PROCESSED / "elections" / "wide").glob("*.csv"))
    if wide:
        rows.append(dict(path="data/processed/elections/wide/*.csv", format="CSV", rows=len(wide),
                         n_columns=None, columns="one file per election: town_id; cousub_geoid; town; <candidates>; All Others; Blanks; Total Votes Cast",
                         key_columns="town_id; cousub_geoid", span="", size_mb=round(sum(f.stat().st_size for f in wide) / 1e6, 2),
                         domain="elections"))
    inv = pd.DataFrame(rows)[["domain", "path", "format", "rows", "n_columns", "key_columns", "span", "size_mb", "columns"]]
    inv.to_csv(ROOT / "docs" / "DATA_INVENTORY.csv", index=False)

    m = pd.read_csv(MANIFEST)
    m["failed"] = m["status"].str.startswith("FAILED")
    ok = m[~m["failed"]].drop_duplicates("path")
    ok = ok.assign(on_disk=ok["path"].map(lambda q: (ROOT / q).stat().st_size if (ROOT / q).exists() else 0))
    raw = ok.groupby("source").agg(files=("path", "count"), downloaded_mb=("bytes", lambda s: round(s.sum() / 1e6, 1)),
                                   on_disk_mb=("on_disk", lambda s: round(s.sum() / 1e6, 1)))
    # a failure counts only if the URL never succeeded later
    succeeded = set(ok["url"])
    fails = m[m["failed"] & ~m["url"].isin(succeeded)].drop_duplicates("url")
    raw["failed_urls"] = fails.groupby("source").size()
    raw = raw.fillna({"failed_urls": 0}).astype({"failed_urls": int}).reset_index()
    raw.to_csv(ROOT / "docs" / "RAW_INVENTORY.csv", index=False)
    fails[["source", "url", "status", "retrieved_utc"]].to_csv(ROOT / "docs" / "FAILED_DOWNLOADS.csv", index=False)
    print(inv[["domain", "path", "rows"]].to_string())
    print(raw.to_string())


if __name__ == "__main__":
    main()
