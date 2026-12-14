"""Parse raw ElectionStats (PD43+) downloads into tidy tables and validate them
against the official totals published by the Secretary of the Commonwealth.

Inputs : data/raw/electionstats/{search,view,municipal,precinct,ballot_questions}/
Outputs: data/processed/elections/
  elections_index.{csv,parquet}            one row per election (metadata + validation flags)
  official_candidate_totals.{csv,parquet}  statewide/district totals as published on PD43+ search pages
  returns_municipal_long.{csv,parquet}     election x town x choice
  returns_precinct_long.parquet            election x ward/precinct x choice (CSV too large -> parquet only + csv.gz)
  wide/<year>_<office>_<stage>[_<district>]_<id>_municipal.csv   one file per election, towns x candidates
  validation_report.csv                    every check, per election

Run:  uv run python scripts/process_electionstats.py
"""
from __future__ import annotations

import html as htmlmod
import io
import json
import re

import numpy as np
import pandas as pd

from common import PROCESSED, RAW, attach_town_id, slug, write_table

R = RAW / "electionstats"
OUT = PROCESSED / "elections"
# PD43+ stores the 2000 state primaries (and the 2000 Democratic presidential primary)
# with the general-election date. Corrections are applied to `date`; the source value
# is kept in `date_pd43`. The 19 Sep 2000 state primary date is from the statutory
# calendar and should be verified against the 2000 PD43 printed volume.
DATE_FIX_NOTE = "PD43+ metadata gives 2000-11-07 for a primary; corrected"


def corrected_date(r):
    if str(r["year"]) == "2000" and "Primary" in str(r["stage"]) and r["date_pd43"] == "2000-11-07":
        return "2000-03-07" if r["office"] == "President" else "2000-09-19"
    return r["date_pd43"]


NONCAND = {"All Others": "all_others", "Blanks": "blanks", "No Preference": "no_preference",
           "Total Votes Cast": "total_votes_cast", "Yes": "yes", "No": "no", "No Nomination": "no_nomination"}


def num(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return np.nan
    s = str(x).replace(",", "").strip()
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else np.nan


# ---------------------------------------------------------------- search pages
def parse_search(path):
    h = path.read_text(errors="replace")
    elections, totals = [], []
    for block in re.split(r'(?=<tr id="election-id-)', h)[1:]:
        eid = re.match(r'<tr id="election-id-(\d+)"', block).group(1)
        tds = re.findall(r"<td[^>]*>([^<]*)</td>", block[:1500])
        year, office, district, stage = [htmlmod.unescape(t).strip() for t in tds[:4]]
        elections.append(dict(election_id=int(eid), year=int(year), office=office, district=district, stage=stage))
        for tr in re.findall(r"<tr class=\"([^\"]*)\">(.*?)</tr>", block, re.S):
            cls, body = tr
            nums = re.findall(r'<td class="number">([^<]*)</td>', body)
            if not nums:
                continue
            nm = re.search(r'<div class="name">(?:<a[^>]*>)?([^<]*)', body)
            if nm:
                name = htmlmod.unescape(nm.group(1)).strip()
                party = re.search(r'<div class="party">([^<]*)</div>', body)
                party = htmlmod.unescape(party.group(1)).strip() if party else ""
                kind = "candidate"
            else:
                name = htmlmod.unescape(re.search(r'<td class="candidate">([^<]*)', body).group(1)).strip()
                party, kind = "", NONCAND.get(name, "other")
            totals.append(dict(election_id=int(eid), choice=name, choice_type=kind,
                               party_or_note=party.strip(" ()"), is_winner="is_winner" in cls,
                               votes_official=num(nums[0])))
    return elections, totals


# ---------------------------------------------------------------- view pages
def parse_view(path):
    h = path.read_text(errors="replace")
    # a page can embed several elections (e.g. joint tickets); take the one matching the file id
    m = re.search(r"election_data\[" + path.stem + r"\] = \{Election:(\{.*?\})\};", h, re.S) or \
        re.search(r"= \{BallotQuestion:(\{.*?\})\};", h, re.S)
    if not m:
        return {}
    d = json.loads(m.group(1))
    keep = ["id", "office_id", "district_id", "is_special", "is_vacancy", "n_seats", "party_primary", "runoff",
            "date", "year", "n_total_votes", "n_blank_votes", "n_no_preference_votes", "n_all_other_votes", "status"]
    return {k: d.get(k) for k in keep if k in d}


# ---------------------------------------------------------------- CSVs
def parse_csv(path, precinct: bool):
    txt = path.read_text(encoding="utf-8-sig", errors="replace")
    raw = pd.read_csv(io.StringIO(txt), header=None, dtype=str, keep_default_na=False)
    header = list(raw.iloc[0])
    choice_cols = header[3:]
    party_row = list(raw.iloc[1]) if len(raw) > 1 and raw.iloc[1, 0] == "" else None
    body = raw.iloc[2:] if party_row is not None else raw.iloc[1:]
    parties = {}
    if party_row is not None:
        for c, p in zip(header[3:], party_row[3:]):
            parties[c] = p
    body = body.copy()
    body.columns = header
    totals = body[body.iloc[:, 0].str.upper() == "TOTALS"]
    body = body[body.iloc[:, 0].str.upper() != "TOTALS"]
    body = body[body.iloc[:, 0].str.strip() != ""]
    unit = body.iloc[:, :3].copy()
    unit.columns = ["town", "ward", "precinct"]
    long = body.iloc[:, 3:].apply(lambda s: s.map(num))
    long = pd.concat([unit.reset_index(drop=True), long.reset_index(drop=True)], axis=1)
    long = long.melt(id_vars=["town", "ward", "precinct"], var_name="choice", value_name="votes")
    long["choice_type"] = long["choice"].map(lambda c: NONCAND.get(c, "candidate"))
    long["party"] = long["choice"].map(lambda c: parties.get(c, ""))
    tot = {c: num(v) for c, v in totals.iloc[0, 3:].items()} if len(totals) else {}
    return long, tot, choice_cols


def wide_name(meta):
    parts = [str(meta["year"]), slug(meta["office"]), slug(meta["stage"])]
    if meta.get("district") and meta["district"] != "Statewide":
        parts.append(slug(meta["district"]))
    if str(meta.get("is_special")) == "1":
        parts.append("special")
    parts.append(str(meta["election_id"]))
    return "_".join(parts) + "_municipal.csv"


def process_elections():
    elections, totals = [], []
    for p in sorted((R / "search").glob("*.html")):
        e, t = parse_search(p)
        elections += e
        totals += t
    idx = pd.DataFrame(elections).drop_duplicates("election_id")
    off = pd.DataFrame(totals).drop_duplicates()
    views = pd.DataFrame([parse_view(p) for p in sorted((R / "view").glob("*.html"))])
    views = views.rename(columns={"id": "election_id"}).astype({"election_id": int})
    idx = idx.merge(views.drop(columns=["year"], errors="ignore"), on="election_id", how="left")
    idx = idx.rename(columns={"date": "date_pd43"})
    idx["date"] = idx.apply(corrected_date, axis=1)
    idx["date_corrected"] = idx["date"] != idx["date_pd43"]

    muni_all, pct_all, checks = [], [], []
    (OUT / "wide").mkdir(parents=True, exist_ok=True)
    unmatched = set()
    for _, meta in idx.iterrows():
        eid = meta["election_id"]
        mpath, ppath = R / "municipal" / f"{eid}.csv", R / "precinct" / f"{eid}.csv"
        if not mpath.exists():
            checks.append(dict(election_id=eid, check="municipal_file_present", ok=False, detail="missing"))
            continue
        m, mtot, cols = parse_csv(mpath, False)
        m = m.drop(columns=["ward", "precinct"])
        m.insert(0, "election_id", eid)
        muni_all.append(m)
        # --- checks: municipal sum == TOTALS row == official search totals == view JSON
        s = m.groupby("choice", sort=False)["votes"].sum()
        bad = {c: (s.get(c), v) for c, v in mtot.items() if not np.isnan(v) and not np.isclose(s.get(c, np.nan), v)}
        checks.append(dict(election_id=eid, check="municipal_sum_eq_file_totals", ok=not bad and bool(mtot), detail=str(bad)[:300] if bad else ("no TOTALS row" if not mtot else "")))
        o = off[(off["election_id"] == eid) & ~off["choice"].str.startswith("...")].set_index("choice")["votes_official"]
        bad = {c: (s.get(c), v) for c, v in o.items() if c in s.index and not np.isclose(s[c], v)}
        # search pages label general-election tickets ("Obama and Biden") differently from file
        # columns; for names not found in the file, require the official count to match some column sum
        missing = [c for c in o.index if c not in s.index and not np.isclose(s.values, o[c]).any()]
        checks.append(dict(election_id=eid, check="municipal_sum_eq_official_search_totals", ok=not bad and not missing,
                           detail=(str(bad)[:300] if bad else "") + (f" not in file: {missing}" if missing else "")))
        tv = s.get("Total Votes Cast", np.nan)
        checks.append(dict(election_id=eid, check="total_votes_eq_view_metadata", ok=bool(np.isclose(tv, num(meta.get("n_total_votes")))),
                           detail=f"{tv} vs {meta.get('n_total_votes')}"))
        w = m.pivot_table(index="town", columns="choice", values="votes", aggfunc="sum", sort=False)
        comp = w.drop(columns=["Total Votes Cast"], errors="ignore").sum(axis=1)
        diff = (comp - w.get("Total Votes Cast", comp)).abs()
        checks.append(dict(election_id=eid, check="row_components_sum_to_total", ok=bool((diff < 0.5).all()),
                           detail=f"{int((diff >= 0.5).sum())} towns differ" if (diff >= 0.5).any() else ""))
        ntown = m["town"].nunique()
        statewide = meta["district"] == "Statewide"
        if statewide:
            checks.append(dict(election_id=eid, check="statewide_has_351_towns", ok=ntown == 351, detail=str(ntown)))
        # --- precincts
        has_pct = False
        if ppath.exists():
            p, ptot, _ = parse_csv(ppath, True)
            has_pct = (p["precinct"].str.strip() != "").any()
            if has_pct:
                p.insert(0, "election_id", eid)
                pct_all.append(p)
                ps = p.groupby(["town", "choice"])["votes"].sum()
                ms = m.groupby(["town", "choice"])["votes"].sum()
                d = (ps.reindex(ms.index) - ms).abs()
                checks.append(dict(election_id=eid, check="precinct_sum_eq_municipal", ok=bool((d.fillna(1) < 0.5).all()),
                                   detail=f"{int((d.fillna(1) >= 0.5).sum())} town-choice cells differ" if (d.fillna(1) >= 0.5).any() else ""))
        idx.loc[idx["election_id"] == eid, ["n_towns", "precinct_level_available", "n_candidates"]] = \
            [ntown, has_pct, sum(1 for c in cols if c not in NONCAND)]
        # wide per-election municipal file with town_id
        w = w.reset_index()
        w, miss = attach_town_id(w, "town")
        unmatched |= set(miss)
        lead = ["town_id", "cousub_geoid", "town"]
        w[lead + [c for c in w.columns if c not in lead]].to_csv(OUT / "wide" / wide_name(meta), index=False)

    print("unmatched town names:", sorted(unmatched))
    muni = pd.concat(muni_all, ignore_index=True)
    muni, _ = attach_town_id(muni, "town")
    pct = pd.concat(pct_all, ignore_index=True)
    pct, _ = attach_town_id(pct, "town")
    pct["ward"] = pct["ward"].replace({"-": ""})
    pct["precinct_key"] = pct["town_id"].astype("Int64").astype(str) + "|" + pct["ward"] + "|" + pct["precinct"]

    meta_cols = ["election_id", "year", "date", "office", "district", "stage", "is_special"]
    muni = muni.merge(idx[meta_cols], on="election_id", how="left")
    pct = pct.merge(idx[meta_cols], on="election_id", how="left")
    order = meta_cols + ["town_id", "cousub_geoid", "town"]
    muni = muni[order + ["choice", "choice_type", "party", "votes"]]
    pct = pct[order + ["ward", "precinct", "precinct_key", "choice", "choice_type", "party", "votes"]]

    # Same-ballot consistency: statewide offices on one ballot (same date & stage) should
    # report identical per-town "Total Votes Cast" (= ballots cast in that primary/general).
    tv = muni[(muni["choice"] == "Total Votes Cast") & (muni["district"] == "Statewide")]
    w = tv.pivot_table(index=["date", "stage", "town"], columns="election_id", values="votes")
    for (date, stage), g in w.groupby(level=[0, 1]):
        g = g.dropna(axis=1, how="all")
        if g.shape[1] < 2:
            continue
        mode = g.mode(axis=1)[0]
        for eid in g.columns:
            d = (g[eid] - mode).dropna()
            nbad = int((d.abs() > 0).sum())
            checks.append(dict(election_id=eid, check="town_total_votes_eq_same_ballot_offices", ok=nbad == 0,
                               detail=f"{nbad} towns differ from modal ballots cast (net {int(d.sum()):+d})" if nbad else ""))
    chk = pd.DataFrame(checks)
    summ = chk.pivot_table(index="election_id", columns="check", values="ok", aggfunc="first")
    summ["all_checks_pass"] = summ.fillna(True).all(axis=1)
    idx = idx.merge(summ.reset_index(), on="election_id", how="left")
    idx["wide_file"] = idx.apply(lambda r: "wide/" + wide_name(r), axis=1)
    idx = idx.sort_values(["year", "office", "district", "stage"])

    write_table(idx, OUT / "elections_index")
    write_table(off.merge(idx[meta_cols], on="election_id"), OUT / "official_candidate_totals")
    write_table(muni, OUT / "returns_municipal_long")
    pct.to_parquet(OUT / "returns_precinct_long.parquet", index=False)
    pct.to_csv(OUT / "returns_precinct_long.csv.gz", index=False, compression="gzip")
    chk.to_csv(OUT / "validation_report.csv", index=False)
    print(f"elections={len(idx)} municipal_rows={len(muni)} precinct_rows={len(pct)}")
    print(chk.groupby("check")["ok"].agg(["sum", "count"]))


if __name__ == "__main__":
    process_elections()
