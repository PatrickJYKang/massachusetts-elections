"""Parse ballot-question downloads (PD43+) and the SoS statewide ballot-measure
archive into tidy tables, validated against official totals.

Outputs (data/processed/ballot_questions/):
  ballot_questions_index.{csv,parquet}       one row per question: year, date, number, type, scope,
                                              location, question text, alias/summary, official totals, checks
  ballot_questions_municipal_long.{csv,parquet}  question x town x response (Yes/No/Blanks/Total)
  ballot_questions_municipal_wide.{csv,parquet}  question x town with yes/no/blank/total, pct_yes
  ballot_questions_precinct_long.parquet (+.csv.gz)
  sos_statewide_measures_archive.csv         statewide measures parsed from sec.state.ma.us archive (2000-2022)
  ballot_questions_validation.csv

Run:  uv run python scripts/process_ballot_questions.py
"""
from __future__ import annotations

import html as H
import json
import re

import numpy as np
import pandas as pd

from common import PROCESSED, RAW, attach_town_id, write_table
from process_electionstats import num, parse_csv

B = RAW / "electionstats" / "ballot_questions"
OUT = PROCESSED / "ballot_questions"
TYPE_FLAGS = {"is_amendment": "Constitutional Amendment", "is_initiative_petition": "Initiative Petition",
              "is_referendum": "Referendum", "is_non_binding": "Public Policy (Non-Binding)",
              "is_county": "County Question", "is_local": "Local Question"}


def strip(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def parse_search():
    rows = {}
    for p in sorted((B / "search").glob("*.html")):
        h = p.read_text(errors="replace")
        for block in re.split(r'(?=<tr id="bq-id-)', h)[1:]:
            qid = int(re.match(r'<tr id="bq-id-(\d+)"', block).group(1))
            cell = lambda c: (m.group(1) if (m := re.search(rf'<td class="{c}"[^>]*>(.*?)</td>', block, re.S)) else "")
            tot = {}
            for name, n in re.findall(r'<div class="name">([^<]*)</div>.*?<td class="number">([^<]*)</td>', block, re.S):
                tot[f"official_{name.strip().lower()}"] = num(n)
            for cls, key in [("n_blank_votes", "official_blanks"), ("n_total_votes", "official_total")]:
                m = re.search(rf'{cls}[^>]*>\s*<td class="candidate">[^<]*</td>\s*<td class="number">([^<]*)</td>', block)
                if m:
                    tot[key] = num(m.group(1))
            rows.setdefault(qid, {}).update(dict(
                question_id=qid, year=int(strip(cell("year first")) or 0), number=strip(cell("number")),
                question_text_search=strip(re.sub(r'<a class="more".*', "", cell("display_question"), flags=re.S)),
                type_label=strip(cell("bq_types")), location_label=strip(cell("bq_location")), **tot))
    return pd.DataFrame(rows.values())


def parse_view(p):
    h = p.read_text(errors="replace")
    i = h.find('{"id":"' + p.stem + '"')
    if i < 0:
        return {"question_id": int(p.stem)}
    d, _ = json.JSONDecoder().raw_decode(h[i:])
    types = [lab for k, lab in TYPE_FLAGS.items() if str(d.get(k)) == "1"]
    return dict(question_id=int(p.stem), date=d.get("date"), question_number=d.get("question_number"),
                question=strip(d.get("question")), question_alias=strip(d.get("question_alias")),
                summary=strip(d.get("summary")), types="; ".join(types),
                district_id=d.get("district_id") or None, locality_id=d.get("locality_id") or None,
                office_id=d.get("office_id") or None, winning_threshold=d.get("winning_threshold"),
                n_yes=num(d.get("n_yes_votes")), n_no=num(d.get("n_no_votes")),
                n_blank=num(d.get("n_blank_votes")), n_total=num(d.get("n_total_votes")), status=d.get("status"))


def scope_of(types, location):
    if location == "Statewide":  # incl. statewide advisory questions (e.g. 2002 Q3)
        return "statewide"
    if any(t in types for t in ["Constitutional Amendment", "Initiative Petition", "Referendum"]) and location in ("Statewide", ""):
        return "statewide"
    if "Public Policy" in types:
        return "legislative_district"
    if "County" in types or location.endswith("County"):
        return "county"
    if "Local" in types:
        return "local"
    return "statewide" if location == "Statewide" else "other"


def parse_sos_archive():
    p = RAW / "sos_ballot_measures" / "balmresults.htm"
    if not p.exists():
        return pd.DataFrame()
    h = p.read_text(errors="replace")
    out = []
    # one accordion per year; split on the year buttons (comment markers are inconsistent)
    for yb in re.split(r'(?=<button class="alt-qa-button")', h)[1:]:
        y = re.match(r'<button class="alt-qa-button"[^>]*>\s*(\d{4})', yb)
        if not y or int(y.group(1)) < 2000:
            continue
        date = strip(m.group(1)) if (m := re.search(r"Election Date:</strong>([^<]*)", yb)) else ""
        tvc = num(strip(m.group(1))) if (m := re.search(r"Total Votes Cast:</strong>([^<]*)", yb)) else np.nan
        for q in re.split(r"<h3>", yb)[1:]:
            title = strip(q.split("</h3>")[0])
            f = lambda lab: strip(m.group(1)) if (m := re.search(lab + r"(.*?)</li>", q, re.S)) else ""
            yes, no, blank = f(r"<i>Yes</i> votes:</b>"), f(r"<i>No</i> votes:</b>"), f(r"<i>Blanks</i>:</b>")
            n = lambda s: num(s.split("–")[0].split("-")[0]) if s else np.nan
            out.append(dict(year=int(y.group(1)), election_date=date, election_total_votes_cast=tvc,
                            question=title, type=f(r"<b>Type:</b>"), outcome=f(r"<b>Outcome:</b>"),
                            yes=n(yes), no=n(no), blanks=n(blank)))
    return pd.DataFrame(out)


def extract_ifv_text():
    """Plain-text copies of the Information for Voters booklets (question wording, summaries, arguments)."""
    import pdfplumber
    src = RAW / "sos_ballot_measures" / "ifv"
    dst = OUT / "ifv_text"
    dst.mkdir(parents=True, exist_ok=True)
    rows = []
    for pdf in sorted(src.glob("*.pdf")):
        try:
            with pdfplumber.open(pdf) as doc:
                text = "\n\n".join(f"[page {i + 1}]\n" + (pg.extract_text() or "") for i, pg in enumerate(doc.pages))
                n = len(doc.pages)
        except Exception as e:
            rows.append(dict(file=pdf.name, pages=0, chars=0, note=f"unreadable: {e}"))
            continue
        (dst / (pdf.stem + ".txt")).write_text(text)
        rows.append(dict(file=pdf.name, pages=n, chars=len(text), note=""))
    pd.DataFrame(rows).to_csv(dst / "_index.csv", index=False)
    print("IFV texts:", len(rows))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    extract_ifv_text()
    idx = parse_search().merge(pd.DataFrame([parse_view(p) for p in sorted((B / "view").glob("*.html"))]),
                               on="question_id", how="outer")
    idx["scope"] = [scope_of(t or "", l or "") for t, l in zip(idx["types"].fillna(idx["type_label"]), idx["location_label"].fillna(""))]

    muni, pct, checks = [], [], []
    for qid in idx["question_id"]:
        mp, pp = B / "municipal" / f"{qid}.csv", B / "precinct" / f"{qid}.csv"
        if not mp.exists():
            checks.append(dict(question_id=qid, check="municipal_file_present", ok=False, detail=""))
            continue
        m, tot, _ = parse_csv(mp, False)
        m = m.drop(columns=["ward", "precinct"])
        m.insert(0, "question_id", qid)
        muni.append(m)
        s = m.groupby("choice")["votes"].sum()
        bad = {c: (s.get(c), v) for c, v in tot.items() if not np.isnan(v) and not np.isclose(s.get(c, np.nan), v)}
        checks.append(dict(question_id=qid, check="municipal_sum_eq_file_totals", ok=not bad, detail=str(bad)[:200] if bad else ""))
        r = idx.loc[idx["question_id"] == qid].iloc[0]
        offl = {"Yes": r.get("n_yes"), "No": r.get("n_no"), "Blanks": r.get("n_blank"), "Total Votes Cast": r.get("n_total")}
        bad = {c: (s.get(c), v) for c, v in offl.items() if pd.notna(v) and not np.isclose(s.get(c, np.nan), v)}
        checks.append(dict(question_id=qid, check="municipal_sum_eq_official_metadata", ok=not bad, detail=str(bad)[:200] if bad else ""))
        idx.loc[idx["question_id"] == qid, ["n_localities", "localities"]] = [m["town"].nunique(), "; ".join(sorted(m["town"].unique()))[:2000]]
        has_pct = False
        if pp.exists():
            p, _, _ = parse_csv(pp, True)
            has_pct = (p["precinct"].str.strip() != "").any()
            if has_pct:
                p.insert(0, "question_id", qid)
                pct.append(p)
                d = (p.groupby(["town", "choice"])["votes"].sum() - m.groupby(["town", "choice"])["votes"].sum()).abs()
                checks.append(dict(question_id=qid, check="precinct_sum_eq_municipal", ok=bool((d.fillna(1) < 0.5).all()),
                                   detail=f"{int((d.fillna(1) >= 0.5).sum())} cells differ" if (d.fillna(1) >= 0.5).any() else ""))
        idx.loc[idx["question_id"] == qid, "precinct_level_available"] = has_pct

    chk = pd.DataFrame(checks)
    summ = chk.pivot_table(index="question_id", columns="check", values="ok", aggfunc="first")
    summ["all_checks_pass"] = summ.fillna(True).all(axis=1)
    idx = idx.merge(summ.reset_index(), on="question_id", how="left").sort_values(["year", "scope", "number"])

    muni = pd.concat(muni, ignore_index=True)
    muni, miss = attach_town_id(muni, "town")
    print("unmatched localities:", miss)
    meta = idx[["question_id", "year", "date", "question_number", "scope", "types"]]
    muni = muni.merge(meta, on="question_id")
    lead = ["question_id", "year", "date", "question_number", "scope", "types", "town_id", "cousub_geoid", "town"]
    muni = muni[lead + ["choice", "votes"]]
    wide = muni.pivot_table(index=lead, columns="choice", values="votes", aggfunc="sum").reset_index()
    wide.columns.name = None
    wide = wide.rename(columns={"Yes": "yes", "No": "no", "Blanks": "blanks", "Total Votes Cast": "total_votes_cast"})
    wide["pct_yes_of_yes_no"] = wide["yes"] / (wide["yes"] + wide["no"])

    write_table(idx, OUT / "ballot_questions_index")
    write_table(muni, OUT / "ballot_questions_municipal_long")
    write_table(wide, OUT / "ballot_questions_municipal_wide")
    if pct:
        pct = pd.concat(pct, ignore_index=True)
        pct, _ = attach_town_id(pct, "town")
        pct["ward"] = pct["ward"].replace({"-": ""})
        pct["precinct_key"] = pct["town_id"].astype("Int64").astype(str) + "|" + pct["ward"] + "|" + pct["precinct"]
        pct = pct.merge(meta, on="question_id")
        pct.to_parquet(OUT / "ballot_questions_precinct_long.parquet", index=False)
        pct.to_csv(OUT / "ballot_questions_precinct_long.csv.gz", index=False, compression="gzip")
    arch = parse_sos_archive()
    if len(arch):
        arch.to_csv(OUT / "sos_statewide_measures_archive.csv", index=False)
        # cross-check statewide totals: archive vs PD43+
        sw = idx[idx["scope"] == "statewide"][["question_id", "year", "n_yes", "n_no"]]
        arch["qnum"] = arch["question"].str.extract(r"Question (\d+)")[0]
        sw = sw.merge(idx[["question_id", "question_number"]], on="question_id")
        mm = arch.merge(sw, left_on=["year", "qnum"], right_on=["year", "question_number"], how="left")
        for _, r in mm.iterrows():
            ok = pd.notna(r["question_id"]) and r["yes"] == r["n_yes"] and r["no"] == r["n_no"]
            checks.append(dict(question_id=r["question_id"], check="statewide_matches_sos_archive", ok=bool(ok),
                               detail="" if ok else f"{r['year']} {r['question']}: archive yes/no {r['yes']:.0f}/{r['no']:.0f} vs PD43+ {r['n_yes']}/{r['n_no']}"))
        chk = pd.DataFrame(checks)
    # Independent source: MEDSL precinct files carry MA ballot questions only for 2020
    medsl = PROCESSED / "medsl" / "ma_precinct_general_2016_2024.parquet"
    if medsl.exists():
        q = pd.read_parquet(medsl)
        q = q[q["office"].str.startswith("STATE QUESTION", na=False)].copy()
        q["question_number"] = q["office"].str.extract(r"(\d+)")[0]
        q = q.groupby(["year", "question_number", "town_id", "candidate"])["votes"].sum().unstack().reset_index()
        w = wide[wide["scope"] == "statewide"].assign(question_number=lambda d: d["question_number"].astype(str))
        j = w.merge(q, on=["year", "question_number", "town_id"], how="inner")
        for qid, g in j.groupby("question_id"):
            nbad = int(((g["yes"] - g["YES"]).abs() + (g["no"] - g["NO"]).abs() + (g["blanks"] - g["BLANKS"]).abs()).gt(0).sum())
            checks.append(dict(question_id=qid, check="town_results_match_medsl", ok=nbad == 0,
                               detail=f"{len(g)} towns compared; {nbad} differ"))
        chk = pd.DataFrame(checks)
    chk.to_csv(OUT / "ballot_questions_validation.csv", index=False)
    print(idx.groupby(["scope"]).size())
    print(idx.groupby("year").size().to_string())
    print(chk.groupby("check")["ok"].agg(["sum", "count"]))


if __name__ == "__main__":
    main()
