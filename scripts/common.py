"""Shared helpers for acquisition scripts.

Conventions
-----------
* Every downloaded file is written under ``data/raw/<source>/...`` and is never
  modified afterwards. Each download is appended to ``data/raw/_manifest.csv``
  with URL, local path, byte size, SHA-256 and UTC retrieval time.
* Processed outputs go under ``data/processed/<domain>/`` (CSV + Parquet).
* The canonical municipality key is ``town_id`` (MassGIS TOWN_ID, 1-351,
  alphabetical). ``cousub_geoid`` (Census 10-digit county subdivision GEOID)
  is carried alongside. See ``data/reference/ma_municipalities.csv``.
"""
from __future__ import annotations

import csv
import hashlib
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REFERENCE = ROOT / "data" / "reference"
MANIFEST = RAW / "_manifest.csv"
MANIFEST_FIELDS = ["source", "url", "path", "bytes", "sha256", "retrieved_utc", "status"]

UA = "Mozilla/5.0 (research data acquisition; python-requests)"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA})


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_LOCK = threading.Lock()


def _log(source: str, url: str, path: Path | None, status: str) -> None:
    with _LOCK:
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        new = not MANIFEST.exists()
        with open(MANIFEST, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
            if new:
                w.writeheader()
            w.writerow({
                "source": source,
                "url": url,
                "path": str(path.relative_to(ROOT)) if path else "",
                "bytes": path.stat().st_size if path and path.exists() else "",
                "sha256": sha256(path) if path and path.exists() else "",
                "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "status": status,
            })


def download(url: str, dest: Path, source: str, *, overwrite: bool = False,
             retries: int = 4, sleep: float = 0.3, timeout: int = 180,
             min_bytes: int = 1, **kw) -> Path | None:
    """Download ``url`` to ``dest`` (skip if present). Logs to the manifest.

    Returns the path, or None on failure (failure is logged, not raised).
    """
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size >= min_bytes and not overwrite:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    last = ""
    for attempt in range(retries):
        try:
            r = SESSION.get(url, timeout=timeout, stream=True, **kw)
            if r.status_code == 200:
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
                if tmp.stat().st_size < min_bytes:
                    last = f"too small ({tmp.stat().st_size} bytes)"
                    tmp.unlink()
                else:
                    tmp.rename(dest)
                    _log(source, url, dest, "ok")
                    time.sleep(sleep)
                    return dest
            else:
                last = f"HTTP {r.status_code}"
        except requests.RequestException as e:  # pragma: no cover - network
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 ** attempt)
    _log(source, url, None, f"FAILED {last}")
    print(f"FAILED {url}: {last}")
    return None


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def norm_town(name: str) -> str:
    """Normalise a municipality name for matching (upper, no punctuation)."""
    s = str(name).upper().strip()
    s = s.replace("&", "AND")
    s = re.sub(r"\b(TOWN|CITY) OF\b", "", s)
    s = re.sub(r"\b(TOWN|CITY)$", "", s.strip())
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # abbreviated compass prefixes used in some PD43+ files ("E. Longmeadow", "N. Adams")
    s = re.sub(r"^([NSEW]) ", lambda m: {"N": "NORTH ", "S": "SOUTH ", "E": "EAST ", "W": "WEST "}[m.group(1)], s)
    return ALIASES.get(s, s)


# Known spelling variants -> MassGIS canonical TOWN name (normalised form)
ALIASES = {
    "MANCHESTER BY THE SEA": "MANCHESTER",
    "MANCHESTER BY SEA": "MANCHESTER",
    "NORTH ATTLEBORO": "NORTH ATTLEBOROUGH",
    "MOUNT WASHINGTON": "MOUNT WASHINGTON",
    "MT WASHINGTON": "MOUNT WASHINGTON",
    "GAY HEAD": "AQUINNAH",
    "TISBURY VINEYARD HAVEN": "TISBURY",
    "BOROUGH OF NORTH ATTLEBOROUGH": "NORTH ATTLEBOROUGH",
    "NORTH ATTLEBOROUG": "NORTH ATTLEBOROUGH",  # truncated in SOC enrollment PDFs 2004-2025
}


def load_towns():
    import pandas as pd
    return pd.read_csv(REFERENCE / "ma_municipalities.csv", dtype={"cousub_geoid": str, "county_fips": str})


def attach_town_id(df, name_col: str):
    """Add town_id/cousub_geoid columns by normalised-name match; report misses."""
    towns = load_towns()
    key = towns.assign(_k=towns["town_name"].map(norm_town))[["_k", "town_id", "cousub_geoid"]]
    out = df.assign(_k=df[name_col].map(norm_town)).merge(key, on="_k", how="left")
    miss = out.loc[out["town_id"].isna(), name_col].drop_duplicates().tolist()
    return out.drop(columns="_k"), miss


def write_table(df, path_no_ext: Path) -> None:
    """Write CSV and Parquet side by side."""
    path_no_ext = Path(path_no_ext)
    path_no_ext.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path_no_ext.with_suffix(".csv"), index=False)
    try:
        df.to_parquet(path_no_ext.with_suffix(".parquet"), index=False)
    except Exception as e:  # mixed-type object columns
        print(f"parquet skipped for {path_no_ext.name}: {e}")
