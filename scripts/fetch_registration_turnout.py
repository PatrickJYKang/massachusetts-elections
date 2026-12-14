"""Acquire Massachusetts voter registration / party enrollment / turnout statistics.

Sources (all Secretary of the Commonwealth, Elections Division):
  1. Registration Statistics page  -> enrollment-breakdown PDFs (+ accessible HTML tables)
  2. Voter Turnout Statistics page -> statewide turnout workbook
  3. Early & Mail Voting Statistics page -> municipal ballot-statistics workbooks
  4. Wayback Machine captures of retired SOC pages / files for years no longer
     linked from the live site
  5. ElectionStats (PD43+) per-office CSV downloads (precinct-level "Total Votes
     Cast" for top-of-ticket races; no registration counts are published there)

Run:  uv run python scripts/fetch_registration_turnout.py [--skip-electionstats]
Then: uv run python scripts/parse_registration_pdfs.py   (builds processed tables)

Idempotent: download() skips files that already exist.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PROCESSED, RAW, SESSION, attach_town_id, download, write_table  # noqa: E402

OUT = RAW / "registration_turnout"
SOC = "https://www.sec.state.ma.us"
REG_PAGE = f"{SOC}/divisions/elections/research-and-statistics/registration-statistics.htm"
TURNOUT_PAGE = f"{SOC}/divisions/elections/research-and-statistics/voter-turnout-statistics.htm"
EARLY_PAGE = f"{SOC}/divisions/elections/research-and-statistics/early-voting-statistics.htm"
# "Election Data & Statistics Hub": precinct-level registration/enrollment
# workbooks (2012-2026) and municipal turnout-by-method workbooks (2016-2026).
HUB_PAGE = f"{SOC}/divisions/elections/research-and-statistics/statistics-hub.htm"
ES = "https://electionstats.state.ma.us"
# sec.state.ma.us sits behind an Imperva/Incapsula front end that answers 403
# when a client *returns* the tracking cookies it set on the previous response
# without having run its JavaScript (observed 2026-12-10). Each request is
# therefore made statelessly (no cookie jar, as curl/wget would by default),
# with an honest research User-Agent and a pause between requests.
POLITE = dict(sleep=3, retries=4)


def soc_download(url, dest, src, **kw):
    SESSION.cookies.clear()
    return download(url, dest, src, **{**POLITE, **kw})

# Enrollment-breakdown PDFs linked from REG_PAGE (as of 2026-12-10). Kept
# explicitly so the run is reproducible if the page changes; the page is also
# scraped and any new links are added.
# (as_of_date or label, election context, path relative to SOC)
REG_PDFS = [
    ("2025-02-01", "february_1", "/divisions/elections/download/research-and-statistics/enrollment_count_20250201.pdf"),
    ("2024-11-05", "state_election", "/divisions/elections/download/research-and-statistics/enrollment_count_20241105.pdf"),
    ("2024-09-03", "state_primary", "/divisions/elections/download/research-and-statistics/enrolment_count_20240903.pdf"),
    ("2024-03-05", "presidential_primary", "/divisions/elections/download/research-and-statistics/enrollment_count_20240305.pdf"),
    ("2023-02-01", "february_1", "/divisions/elections/download/research-and-statistics/enrollment_count_20230201.pdf"),
    ("2022-10-29", "state_election", "/divisions/elections/download/research-and-statistics/enrollment_count_20221029.pdf"),
    ("2022-08-27", "state_primary", "/divisions/elections/download/research-and-statistics/enrollment_count_20220827.pdf"),
    ("2021-02-01", "february_1", "/divisions/elections/download/registration/enrollment_count_20210201.pdf"),
    ("2020-10-24", "state_election", "/divisions/elections/download/registration/enrollment_count_20201024.pdf"),
    ("2020-08-22", "state_primary", "/divisions/elections/download/registration/enrollment_count_20200822.pdf"),
    ("2020-02-12", "presidential_primary", "/divisions/elections/download/registration/enrollment_count_20200212.pdf"),
    ("2019-02-01", "february_1", "/divisions/elections/download/registration/enrollment_count_20190201.pdf"),
    ("2018-10-17", "state_election", "/divisions/elections/download/registration/enrollment_count_20181017.pdf"),
    ("2018-08-15", "state_primary", "/divisions/elections/download/registration/enrollment_count_20180815.pdf"),
    ("2017-02-01", "february_1", "/divisions/elections/download/registration/enrollment_count_20170201.pdf"),
    ("2016-10-19", "state_election", "/divisions/elections/download/registration/enrollment_counts_20161019.pdf"),
    ("2016-08-19", "state_primary", "/divisions/elections/download/registration/enrollment_count_20160819.pdf"),
    ("2016-02-10", "presidential_primary", "/divisions/elections/download/registration/enrollment_counts_20160210.pdf"),
    ("2015-02-01", "february_1", "/divisions/elections/download/registration/enrollment_counts_20150201.pdf"),
    ("2014-10-15", "state_election", "/divisions/elections/download/registration/enrollment_counts_20141015.pdf"),
    ("2014-08-20", "state_primary", "/divisions/elections/download/registration/enrollment_counts_20140820.pdf"),
    ("2013", "special_state_election", "/divisions/elections/download/registration/2013-Special-State-Election-Enrollment-Stats.pdf"),
    ("2013", "special_state_primary", "/divisions/elections/download/registration/2013-Special-State-Primary-Enrollment-Stats.pdf"),
    ("2012", "state_election", "/divisions/elections/download/registration/06NOV2012_ST_Party_Enrollment_Stats_3.pdf"),
    ("2012", "state_primary", "/divisions/elections/download/registration/Sept-6-2012-State-Primary-Party-Registration.pdf"),
    ("2012", "presidential_primary", "/divisions/elections/download/registration/2012-PP-Party-Enrollment.pdf"),
    ("2010", "state_election", "/divisions/elections/download/registration/enrollment_count_regdt_10132010.pdf"),
    ("2010", "state_primary", "/divisions/elections/download/registration/Party_Registration_for_State_Primary_082510.pdf"),
    ("2008", "state_election", "/divisions/elections/download/registration/st_county_town_enroll_breakdown_08.pdf"),
    ("2008", "presidential_primary", "/divisions/elections/download/registration/pp_county_town_enroll_breakdown_08.pdf"),
    ("2006", "state_election", "/divisions/elections/download/registration/county_town_enroll_breakdown_06.pdf"),
    ("2006", "state_primary", "/divisions/elections/download/registration/stparty06.pdf"),
    ("2004", "state_election", "/divisions/elections/download/registration/stparty.pdf"),
    ("2004", "presidential_primary", "/divisions/elections/download/registration/partyenrollstat.pdf"),
]

ACCESSIBLE_HTML = [
    "/divisions/elections/research-and-statistics/accessible-table/enrollment-breakdown-2025.htm",
    "/divisions/elections/research-and-statistics/accessible-table/enrollment-breakdown-2024.htm",
]

TURNOUT_FILES = [
    "/divisions/elections/download/statistics/Voter-Turnout-Statistics.xlsx",
]

EARLY_FILES = [
    "/divisions/elections/download/research-and-statistics/2024-State-Election-Ballot-Statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2024-State-Primary-Turnout-Ballot-Statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2024-presidential-ballot-primary-statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2022-State-Election-Early-and-Vote-by-Mail-Statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2022-State-Primary-Early-and-Vote-by-Mail-Statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2020-State-Election-Early-and-Vote-by-Mail-Statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2020-State-Primary-Early-and-Vote-by-Mail-Statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2020-Presidential-Primary-Early-and-Absentee-Statistics.xlsx",
    "/divisions/elections/download/research-and-statistics/2018-State-Election-Early-and-Absentee-Statistics.xlsx",
    # linked relatively from the page (resolves under research-and-statistics/, not download/)
    "/divisions/elections/research-and-statistics/2016-State-Election-Early-and-Absentee-Statistics.xlsx",
]


def links(page_path: Path, base: str, pattern: str) -> list[str]:
    t = page_path.read_text(errors="replace")
    hrefs = re.findall(r'href="([^"]+)"', t, flags=re.I)
    return sorted({urljoin(base, html.unescape(h)) for h in hrefs if re.search(pattern, h, re.I)})


def fetch_soc() -> None:
    src = "registration_turnout/soc"
    pages = OUT / "soc" / "pages"
    for url in (REG_PAGE, TURNOUT_PAGE, EARLY_PAGE, HUB_PAGE):
        soc_download(url, pages / Path(url).name, src, min_bytes=5000)

    # registration PDFs: hard-coded list + anything new on the page
    urls = [SOC + p for _, _, p in REG_PDFS]
    reg_page = pages / Path(REG_PAGE).name
    if reg_page.exists():
        for u in links(reg_page, REG_PAGE, r"\.pdf$"):
            if "/download/" in u and u not in urls and re.search(r"enrol|party|regist", u, re.I):
                print("new registration PDF linked from page:", u)
                urls.append(u)
    for u in urls:
        soc_download(u, OUT / "soc" / "enrollment_pdfs" / Path(u).name, src, min_bytes=5000)
    for p in ACCESSIBLE_HTML:
        soc_download(SOC + p, OUT / "soc" / "enrollment_html" / Path(p).name, src, min_bytes=20000)

    for p in TURNOUT_FILES:
        soc_download(SOC + p, OUT / "soc" / "turnout" / Path(p).name, src, min_bytes=5000)
    early = [SOC + p for p in EARLY_FILES]
    ep = pages / Path(EARLY_PAGE).name
    if ep.exists():
        for u in links(ep, EARLY_PAGE, r"\.xlsx?$"):
            if u not in early:
                print("new early-voting workbook linked from page:", u)
                early.append(u)
    for u in early:
        soc_download(u, OUT / "soc" / "early_voting" / Path(u).name, src, min_bytes=5000)

    # Statistics Hub workbooks (everything under hub-content/ linked from the page)
    hp = pages / Path(HUB_PAGE).name
    if hp.exists():
        for u in links(hp, HUB_PAGE, r"hub-content/.*\.xlsx?$"):
            soc_download(u, OUT / "soc" / "hub" / Path(u).name, src, min_bytes=5000)
    else:
        print("statistics hub page missing; hub workbooks not fetched")


# --------------------------------------------------------------------------
# Wayback Machine: retired SOC pages/files for years not linked on live site
# --------------------------------------------------------------------------
# (wayback timestamp, original URL, local name). Timestamps were located via the
# CDX API (see docs/sources/registration_turnout.md); "id_" returns raw bytes.
WAYBACK = [
    # statewide enrollment history table (old SOC page), 1948-Oct 2004
    ("20041207193526", "http://www.sec.state.ma.us/ele/eleenr/enridx.htm", "enridx_20041207.htm"),
    # same page, later edition (1948-2018)
    ("20181111184314", "http://www.sec.state.ma.us/ele/eleenr/enridx.htm", "enridx_20181111.htm"),
    # 2015 enrollment-statistics index page (lists the 2004-2015 PDFs)
    ("20150620135250", "http://www.sec.state.ma.us/ele/eleenrollmentstats/enrollmentstats.htm", "enrollmentstats_20150620.htm"),
    # 2004 index page and its "political designation" companion PDFs (not on live site)
    ("20101106005522", "http://www.sec.state.ma.us:80/ele/ele04/ele04idx.htm", "ele04idx_20101106.htm"),
    ("2005", "http://www.sec.state.ma.us/ele/elepdf/poldesstat.pdf", "poldesstat_2004pp.pdf"),
    ("2005", "http://www.sec.state.ma.us/ele/elepdf/stpoldes.pdf", "stpoldes_2004se.pdf"),
    # 2010 / 2012 political-designation companions (not on live site)
    ("20101226041255", "http://www.sec.state.ma.us/ele/ele10/enrollment_count_desig_regdt_10132010.pdf", "enrollment_count_desig_regdt_10132010.pdf"),
    ("20121107193658", "http://www.sec.state.ma.us/ele/ele12/06NOV2012_ST_Designations_Enrollment_Stats_3.pdf", "06NOV2012_ST_Designations_Enrollment_Stats_3.pdf"),
    ("20120822184331", "http://www.sec.state.ma.us/ele/elepdf/2012_PP_Political_Designation_Enrollment.pdf", "2012_PP_Political_Designation_Enrollment.pdf"),
    # SOC explanation of the inactive-voter list (2015)
    ("20150620135717", "http://www.sec.state.ma.us/ele/eleinactivevoters/inactivevotersidx.htm", "inactivevoters_20150620.htm"),
    # 2000 / 2002 election index pages (checked: no enrollment-by-town report linked)
    ("20071105031600", "http://www.sec.state.ma.us:80/ele/ele00/ele00idx.htm", "ele00idx_20071105.htm"),
    ("20041119210820", "http://www.sec.state.ma.us:80/ele/ele02/ele02idx.htm", "ele02idx_20041119.htm"),
]


def fetch_wayback() -> None:
    src = "registration_turnout/wayback"
    for ts, orig, name in WAYBACK:
        url = f"https://web.archive.org/web/{ts}id_/{orig}"
        download(url, OUT / "wayback" / name, src, min_bytes=2000, retries=5, sleep=2)


# --------------------------------------------------------------------------
# ElectionStats: precinct-level "Total Votes Cast" for top-of-ticket races
# --------------------------------------------------------------------------
ES_ELECTIONS_FILE = OUT / "electionstats" / "_election_ids.csv"


def es_search(year: int, office_id: int, stage: str) -> list[tuple[str, str]]:
    """Return [(election_id, title)] from the ElectionStats search page."""
    url = f"{ES}/elections/search/year_from:{year}/year_to:{year}/office_id:{office_id}/stage:{stage}"
    for attempt in range(4):
        try:
            r = SESSION.get(url, timeout=120)
            if r.status_code == 200:
                break
        except Exception:  # pragma: no cover
            pass
        time.sleep(2 ** attempt)
    else:
        return []
    ids = re.findall(r'id="election-id-(\d+)"', r.text)
    out = []
    for i in dict.fromkeys(ids):
        m = re.search(rf'id="election-id-{i}".*?</tr>', r.text, flags=re.S)
        txt = re.sub(r"<[^>]+>", " ", m.group(0)) if m else ""
        out.append((i, re.sub(r"\s+", " ", html.unescape(txt)).strip()))
    return out


def fetch_electionstats() -> None:
    """Download precinct CSVs for statewide top-of-ticket contests 2000-2026:
    President, Governor and U.S. Senate (general elections incl. specials, and
    the party primaries for each). Their "Total Votes Cast" column (candidates +
    all others + blanks) equals the number of ballots counted for that office."""
    import csv
    src = "registration_turnout/electionstats"
    rows = []
    seen = set()
    for y in range(2000, 2027):
        for office in (1, 3, 6):          # President, Governor, U.S. Senate
            for stage in ("General", "Primaries"):
                for eid, title in es_search(y, office, stage):
                    if eid in seen:
                        continue
                    seen.add(eid)
                    view = download(f"{ES}/elections/view/{eid}/",
                                    OUT / "electionstats" / "views" / f"{eid}.html", src,
                                    min_bytes=5000, sleep=0.5)
                    meta = es_meta(view) if view else {}
                    rows.append({"year": y, "office_id": office, "search_stage": stage,
                                 "election_id": eid,
                                 **{k: meta.get(k, "") for k in ES_META_FIELDS}})
                    download(f"{ES}/elections/download/{eid}/precincts_include:1/",
                             OUT / "electionstats" / f"{eid}_precincts.csv", src,
                             min_bytes=500, sleep=0.5)
                time.sleep(0.5)
    ES_ELECTIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(ES_ELECTIONS_FILE, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["year", "office_id", "search_stage", "election_id", *ES_META_FIELDS])
        w.writeheader()
        w.writerows(rows)


ES_META_FIELDS = ["date", "party_primary", "is_special", "district_id", "n_total_votes",
                  "n_blank_votes", "n_all_other_votes", "n_no_preference_votes"]


def es_meta(view_path: Path) -> dict:
    """Election metadata embedded in an ElectionStats view page as JSON."""
    import json
    t = view_path.read_text(errors="replace")
    m = re.search(r"election_data\[\d+\] = \{Election:(\{[^}]*\})", t)
    return json.loads(m.group(1)) if m else {}

# ==========================================================================
# BUILD: processed tables
# ==========================================================================
PROC = PROCESSED / "registration_turnout"

# Statewide election dates (checked against ElectionStats election metadata
# in build(); see validation output).
STATE_ELECTION = {2000: "2000-11-07", 2002: "2002-11-05", 2004: "2004-11-02", 2006: "2006-11-07",
                  2008: "2008-11-04", 2010: "2010-11-02", 2012: "2012-11-06", 2014: "2014-11-04",
                  2016: "2016-11-08", 2018: "2018-11-06", 2020: "2020-11-03", 2022: "2022-11-08",
                  2024: "2024-11-05", 2026: "2026-11-03"}
STATE_PRIMARY = {2000: "2000-09-19", 2002: "2002-09-17", 2004: "2004-09-14", 2006: "2006-09-19",
                 2008: "2008-09-16", 2010: "2010-09-14", 2012: "2012-09-06", 2014: "2014-09-09",
                 2016: "2016-09-08", 2018: "2018-09-04", 2020: "2020-09-01", 2022: "2022-09-06",
                 2024: "2024-09-03", 2026: "2026-09-01"}
PRES_PRIMARY = {2000: "2000-03-07", 2004: "2004-03-02", 2008: "2008-02-05", 2012: "2012-03-06",
                2016: "2016-03-01", 2020: "2020-03-03", 2024: "2024-03-05"}
SPECIALS = {"special_state_primary": {2009: "2009-12-08", 2013: "2013-04-30"},
            "special_state_election": {2010: "2010-01-19", 2013: "2013-06-25"}}


def election_date(etype: str, year: int) -> str | None:
    d = {"state_election": STATE_ELECTION, "state_primary": STATE_PRIMARY,
         "presidential_primary": PRES_PRIMARY, **SPECIALS}.get(etype, {})
    return d.get(year)


PARTY_COLS = ["democratic", "republican", "unenrolled", "libertarian", "green_rainbow",
              "united_independent", "working_families", "political_designations", "other"]


def _harmonise(df):
    import pandas as pd
    for c in PARTY_COLS + ["registered_total"]:
        if c not in df:
            df[c] = pd.NA
    num = df[PARTY_COLS + ["registered_total"]].apply(pd.to_numeric, errors="coerce")
    df["harm_dem"] = num["democratic"]
    df["harm_rep"] = num["republican"]
    df["harm_unenrolled"] = num["unenrolled"]
    df["harm_other"] = num["registered_total"] - num[["democratic", "republican", "unenrolled"]].sum(axis=1, min_count=3)
    return df


def _town_ids(df, col="town"):
    out, miss = attach_town_id(df, col)
    if miss:
        print(f"  UNMATCHED town names ({len(miss)}):", miss[:20])
    out["town_id"] = out["town_id"].astype("Int64")
    return out


def build_enrollment(checks: list) -> None:
    import pandas as pd
    import parse_registration_pdfs as P

    rows, problems = P.parse_all(P.OCR_CACHE)
    for pr in problems:
        print("  pdf-parse:", pr)
    df = pd.DataFrame(rows)
    meta = {Path(p).name: (ctx, label) for label, ctx, p in REG_PDFS}
    df["election_type"] = df["source_file"].map(lambda f: meta.get(f, ("", ""))[0])
    df["election_year"] = df["as_of_date"].str[:4].astype(int)
    # Jan/Feb 2008 report is for the Feb 2008 presidential primary
    df["election_date"] = [election_date(t.replace("special_", "special_"), y) if t != "february_1" else None
                           for t, y in zip(df["election_type"], df["election_year"])]
    df["source"] = "SOC enrollment breakdown PDF" + df.get("ocr", pd.Series(False, index=df.index)).map(
        lambda x: " (OCR)" if x is True else "")
    df["source_url"] = df["source_file"].map(
        {Path(p).name: SOC + p for _, _, p in REG_PDFS})

    # town rows: attach town_id; county from the crosswalk (OCR county headers
    # are occasionally misread, so the page context is not relied upon)
    from common import load_towns
    cw = load_towns().set_index("town_id")["county_name"]
    tmask = df.level == "town"
    tt = _town_ids(df[tmask].rename(columns={"name": "town"}))
    tt.index = df.index[tmask]
    df.loc[tmask, "town_id"] = tt["town_id"]
    df.loc[tmask, "cousub_geoid"] = tt["cousub_geoid"]
    df.loc[tmask, "county"] = tt["town_id"].map(cw)
    df.loc[tmask, "town"] = tt["town"]

    # ---- validation: town rows vs county/state totals (as published)
    for f, g in df.groupby("source_file"):
        towns = g[g.level == "town"]
        cnty = g[(g.level == "county") & (g.page == 1)] if (g.level == "county").any() else g.iloc[0:0]
        state = g[g.level == "state"]
        cols = [c for c in ["registered_total", "democratic", "republican", "unenrolled", "libertarian",
                            "green_rainbow", "united_independent", "working_families"]
                if c in g and towns[c].notna().any()]
        for c in cols:
            tsum = towns.groupby(towns["county"].str.upper())[c].sum()
            csum = cnty.set_index(cnty["county"].str.upper())[c]
            diff = (tsum - csum).dropna()
            st = state[c].iloc[0] if len(state) else None
            checks.append({"check": "enrollment_towns_sum_to_county", "file": f, "column": c,
                           "n_units": len(diff), "n_mismatch": int((diff != 0).sum()),
                           "max_abs_diff": float(diff.abs().max()) if len(diff) else None})
            checks.append({"check": "enrollment_towns_sum_to_state", "file": f, "column": c,
                           "n_units": 1, "n_mismatch": int(st is not None and towns[c].sum() != st),
                           "max_abs_diff": float(abs(towns[c].sum() - st)) if st is not None else None})
        checks.append({"check": "enrollment_town_count", "file": f, "column": "",
                       "n_units": len(towns), "n_mismatch": int(len(towns) != 351), "max_abs_diff": None})
        # town-level "other" residual vs published county political designations (+ minor parties)
        if "political_designations" in cnty and cnty["political_designations"].notna().any():
            t = towns.copy()
            pub = [c for c in ["democratic", "republican", "unenrolled", "libertarian", "green_rainbow",
                               "united_independent", "working_families"] if c in t and t[c].notna().any()]
            t["resid"] = t["registered_total"] - t[pub].sum(axis=1)
            diff = t.groupby(t["county"].str.upper())["resid"].sum() - cnty.set_index(
                cnty["county"].str.upper())["political_designations"]
            checks.append({"check": "town_residual_equals_county_political_designations", "file": f,
                           "column": "political_designations", "n_units": len(diff.dropna()),
                           "n_mismatch": int((diff.dropna() != 0).sum()),
                           "max_abs_diff": float(diff.abs().max())})

    keep = ["town_id", "cousub_geoid", "town", "county", "as_of_date", "election_type", "election_date",
            "registered_total", "registered_active", "registered_inactive", "precincts"] + PARTY_COLS + [
            "harm_dem", "harm_rep", "harm_unenrolled", "harm_other", "parties_reported",
            "source", "source_file", "source_url", "ocr_repaired_cells"]

    def finish(d):
        d = _harmonise(d)
        pub = [c for c in PARTY_COLS if c in d and d[c].notna().any()]
        d["parties_reported"] = d.apply(lambda r: ";".join(c for c in pub if pd.notna(r.get(c))), axis=1)
        for c in keep:
            if c not in d:
                d[c] = pd.NA
        return d

    town = df[df.level == "town"].copy()
    town["town_id"] = town["town_id"].astype("Int64")

    # ---- Statistics Hub workbooks (county / municipality / precinct), 2012-2026
    hub_muni, hub_prec, hub_cnty = load_hub_registration(df)
    # validation: hub municipality vs PDF town values for the same as_of_date
    m = hub_muni.merge(town, on=["town_id", "as_of_date"], suffixes=("_hub", "_pdf"))
    for c in ["registered_total", "democratic", "republican", "unenrolled"]:
        d = (m[f"{c}_hub"] - m[f"{c}_pdf"]).dropna()
        for f, dd in d.groupby(m.loc[d.index, "source_file_hub"]):
            checks.append({"check": "hub_municipality_equals_pdf_town", "file": f, "column": c,
                           "n_units": len(dd), "n_mismatch": int((dd != 0).sum()),
                           "max_abs_diff": float(dd.abs().max())})
    # validation: hub precincts sum to hub municipalities
    for f, g in hub_prec.groupby("source_file"):
        ps = g.groupby("town_id")["registered_total"].sum()
        ms = hub_muni[hub_muni.source_file == f].set_index("town_id")["registered_total"]
        d = (ps - ms).dropna()
        checks.append({"check": "hub_precincts_sum_to_municipality", "file": f, "column": "registered_total",
                       "n_units": len(d), "n_mismatch": int((d != 0).sum()), "max_abs_diff": float(d.abs().max())})

    # town table: PDFs, plus hub municipality rows for snapshots with no PDF (2026)
    extra = hub_muni[~hub_muni["as_of_date"].isin(town["as_of_date"])]
    town = pd.concat([town, extra], ignore_index=True)
    town = finish(town)[keep].sort_values(["as_of_date", "town_id"])
    write_table(town, PROC / "enrollment_town")

    county = df[(df.level == "county") & (df.page == 1)].copy()
    county = pd.concat([county, hub_cnty[~hub_cnty["as_of_date"].isin(county["as_of_date"])]], ignore_index=True)
    county = finish(county)
    ckeep = ["county", "as_of_date", "election_type", "election_date", "registered_total", "precincts"] + \
        PARTY_COLS + ["harm_dem", "harm_rep", "harm_unenrolled", "harm_other", "source", "source_file"]
    write_table(county[ckeep].sort_values(["as_of_date", "county"]), PROC / "enrollment_county")

    state = df[df.level == "state"].copy()
    hs = hub_cnty.groupby(["as_of_date", "election_type", "election_date", "source", "source_file"],
                          dropna=False)[["registered_total", "democratic", "republican", "unenrolled", "other"]
                                         ].sum(min_count=1).reset_index()
    state = pd.concat([state, hs[~hs["as_of_date"].isin(state["as_of_date"])]], ignore_index=True)
    state = finish(state)
    skeep = ["as_of_date", "election_type", "election_date", "registered_total", "precincts"] + PARTY_COLS + \
        ["harm_dem", "harm_rep", "harm_unenrolled", "harm_other", "source", "source_file"]
    write_table(state[skeep].sort_values("as_of_date"), PROC / "enrollment_state")

    prec = finish(hub_prec)
    pkeep = ["town_id", "cousub_geoid", "town", "county", "ward", "precinct", "as_of_date", "as_of_date_basis",
             "election_type", "election_date", "registered_total", "democratic", "republican", "unenrolled",
             "libertarian", "green_rainbow", "united_independent", "other",
             "harm_dem", "harm_rep", "harm_unenrolled", "harm_other", "source_file", "source_url"]
    write_table(prec[pkeep].sort_values(["as_of_date", "town_id", "ward", "precinct"]),
                PROC / "enrollment_precinct")
    print(f"  enrollment: town {len(town)}, county {len(county)}, state {len(state)}, precinct {len(prec)}")


HUB_COLS = {"total voters": "registered_total", "registered voters": "registered_total",
            "democratic": "democratic", "republican": "republican", "unenrolled": "unenrolled",
            "green-rainbow": "green_rainbow", "united independent party": "united_independent",
            "libertarian": "libertarian", "other": "other", "city/town": "town", "municipality": "town",
            "democrat": "democratic", "county": "county",
            "ward": "ward", "precinct": "precinct"}
COUNTY_NAMES = {"BARNSTABLE", "BERKSHIRE", "BRISTOL", "DUKES", "ESSEX", "FRANKLIN", "HAMPDEN", "HAMPSHIRE",
                "MIDDLESEX", "NANTUCKET", "NORFOLK", "PLYMOUTH", "SUFFOLK", "WORCESTER"}
HUB_TYPE = {"state-reg": "state_election", "state-primary": "state_primary", "pres-primary": "presidential_primary",
            "february-reg": "february_1", "feb-reg": "february_1"}


def load_hub_registration(pdf_rows):
    """Read the Statistics Hub registration workbooks. Each workbook's as-of
    date is taken from the enrollment PDF whose statewide registered total is
    identical; where no PDF exists (2026) the registration deadline (election
    day minus 10 days, M.G.L. c.51 s.26) is used and flagged."""
    import openpyxl
    import pandas as pd
    from datetime import date, timedelta

    pdf_state = pdf_rows[pdf_rows.level == "state"].set_index("registered_total")["as_of_date"].to_dict()
    muni, prec, cnty = [], [], []
    for f in sorted((OUT / "soc" / "hub").glob("*.xlsx")):
        key = re.sub(r"^\d{4}-", "", f.stem.lower())
        if key not in HUB_TYPE:
            continue
        etype, year = HUB_TYPE[key], int(f.stem[:4])
        wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
        sheets = {}
        for ws in wb.worksheets:
            vals = list(ws.iter_rows(values_only=True))
            hdr = [HUB_COLS.get(str(h).strip().lower(), str(h).strip().lower()) if h is not None else None
                   for h in vals[0]]
            keep_ix = [i for i, h in enumerate(hdr) if h is not None]
            d = pd.DataFrame([[r[i] for i in keep_ix] for r in vals[1:] if r and r[0] is not None],
                             columns=[hdr[i] for i in keep_ix])
            sheets[ws.title.strip().lower()] = d
        c, m, p = sheets["by county"], sheets["by municipality"], sheets["by precinct"]
        # drop statewide-total rows
        c = c[c["county"].astype(str).str.strip().str.upper().isin(COUNTY_NAMES)]
        m = m[~m["town"].astype(str).str.upper().str.contains("TOTAL")]
        p = p[~p["town"].astype(str).str.upper().str.contains("TOTAL") & p["precinct"].notna()]
        total = int(c["registered_total"].sum())
        as_of = pdf_state.get(total)
        basis = "matched to enrollment PDF with identical statewide total"
        edate = election_date(etype, year) if etype != "february_1" else None
        if as_of is None:
            if etype == "february_1":
                as_of, basis = f"{year}-02-01", "February 1 (odd-year convention; no PDF to match)"
            else:
                ed = date.fromisoformat(edate)
                as_of = (ed - timedelta(days=10)).isoformat()
                basis = "registration deadline = election date - 10 days (not printed in source; no PDF to match)"
        common = dict(as_of_date=as_of, as_of_date_basis=basis, election_type=etype, election_date=edate,
                      source="SOC Election Data & Statistics Hub workbook", source_file=f.name,
                      source_url=f"{SOC}/divisions/elections/research-and-statistics/hub-content/{f.name}")
        m = m.assign(**common)
        m["town"] = m["town"].astype(str).str.strip()
        p = p.assign(**common)
        p["town"] = p["town"].astype(str).str.strip()
        p["county"] = p["county"].astype(str).str.strip().str.title()
        p["ward"] = p["ward"].astype(str).str.strip().replace({"0": "", "-": "", "None": ""})
        p["precinct"] = p["precinct"].astype(str).str.strip()
        c = c.assign(**common)
        c["county"] = c["county"].astype(str).str.strip().str.title()
        muni.append(m)
        prec.append(p)
        cnty.append(c)
    muni = _town_ids(pd.concat(muni, ignore_index=True))
    prec = _town_ids(pd.concat(prec, ignore_index=True))
    # county for municipal rows from the crosswalk
    from common import load_towns
    cw = load_towns().set_index("town_id")["county_name"]
    muni["county"] = muni["town_id"].map(cw)
    return muni, prec, pd.concat(cnty, ignore_index=True)


# --------------------------------------------------------------- turnout
def build_turnout_statewide(checks: list):
    import openpyxl
    import pandas as pd
    f = OUT / "soc" / "turnout" / "Voter-Turnout-Statistics.xlsx"
    wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
    types = {"State Elections": "state_election", "State Primaries": "state_primary",
             "Presidential Primaries": "presidential_primary"}
    out = []
    for ws in wb.worksheets:
        et = types[ws.title.strip()]
        for r in list(ws.iter_rows(values_only=True))[1:]:
            if r and isinstance(r[0], (int, float)) and r[1] is not None:
                y = int(r[0])
                out.append({"election_type": et, "year": y, "election_date": election_date(et, y),
                            "registered_voters": int(r[1]), "total_votes_cast": int(r[2]),
                            "turnout_pct_published": round(float(r[3]) * 100, 4) if r[3] is not None else None})
    d = pd.DataFrame(out)
    d["turnout_pct_computed"] = (100 * d.total_votes_cast / d.registered_voters).round(4)
    d["source_file"] = f.name
    d["source_url"] = SOC + TURNOUT_FILES[0]
    write_table(d.sort_values(["election_type", "year"]), PROC / "turnout_statewide")
    print(f"  turnout_statewide: {len(d)} rows ({d.year.min()}-{d.year.max()})")
    return d


# Municipal ballot-statistics workbooks (Statistics Hub / Early & Mail Voting page).
# cols: canonical -> 0-based column index on the given sheet; data rows are rows
# whose first cell is a municipality name.
TURNOUT_SPECS = {
    "2016-state-turnout.xlsx": dict(etype="state_election", year=2016, sheets={
        0: {"ballots_absentee": 1, "ballots_early": 2, "ballots_election_day": 4, "ballots_cast": 5,
            "registered_voters": 6}}),
    "2018-State-Election-Early-and-Absentee-Statistics.xlsx": dict(etype="state_election", year=2018, sheets={
        0: {"ballots_absentee": 1, "ballots_early": 2, "ballots_election_day": 4, "ballots_cast": 5,
            "registered_voters": 6}}),
    "2020-Presidential-Primary-Early-and-Absentee-Statistics.xlsx": dict(
        etype="presidential_primary", year=2020, sheets={
            0: {"registered_voters": 1, "ballots_absentee": 7, "ballots_early": 13, "ballots_election_day": 25,
                "ballots_cast": 31}},
        party={0: {"Democratic": 27, "Republican": 28, "Libertarian": 29, "Green-Rainbow": 30}}),
    "2020-State-Election-Early-and-Vote-by-Mail-Statistics.xlsx": dict(etype="state_election", year=2020, sheets={
        "Turnout & Overview": {"registered_voters": 1, "ballots_cast": 2},
        "Turnout by Method": {"ballots_mail": 1, "ballots_early": 4, "ballots_election_day": 7}}),
    "2020-State-Primary-Early-and-Vote-by-Mail-Statistics.xlsx": dict(etype="state_primary", year=2020, sheets={
        "Turnout & Overview": {"registered_voters": 1, "ballots_cast": 2},
        "Turnout by Method": {"ballots_mail": 1, "ballots_early": 4, "ballots_election_day": 7}}),
    "2022-State-Election-Early-and-Vote-by-Mail-Statistics.xlsx": dict(etype="state_election", year=2022, sheets={
        "Overall Turnout": {"registered_voters": 1, "ballots_mail": 3, "ballots_early": 4,
                            "ballots_election_day": 5, "ballots_cast": 6}}),
    "2022-State-Primary-Early-and-Vote-by-Mail-Statistics.xlsx": dict(etype="state_primary", year=2022, sheets={
        "Overall Turnout": {"registered_voters": 1, "ballots_mail": 3, "ballots_early": 4,
                            "ballots_election_day": 5, "ballots_cast": 6}},
        party={"Democratic": {"Democratic": 5}, "Republican": {"Republican": 5}}),
    "2024-State-Election-Ballot-Statistics.xlsx": dict(etype="state_election", year=2024, sheets={
        "Overall Turnout": {"registered_voters": 1, "ballots_cast": 2, "ballots_mail": 4, "ballots_early": 5,
                            "ballots_election_day": 6}}),
    "2024-State-Primary-Turnout-Ballot-Statistics.xlsx": dict(etype="state_primary", year=2024, sheets={
        "Overall Turnout": {"registered_voters": 1, "ballots_cast": 2, "ballots_mail": 4, "ballots_early": 5,
                            "ballots_election_day": 6}},
        party={"Democratic Turnout": {"Democratic": 3}, "Republican Turnout": {"Republican": 3}}),
    "2024-presidential-ballot-primary-statistics.xlsx": dict(etype="presidential_primary", year=2024, sheets={
        "Overall Turnout": {"registered_voters": 1, "ballots_cast": 2, "ballots_mail": 4, "ballots_early": 5,
                            "ballots_election_day": 6}},
        party={"Democratic Turnout": {"Democratic": 3}, "Republican Turnout": {"Republican": 3},
               "Libertarian Turnout": {"Libertarian": 3}}),
    "2026-State-Primary-Turnout-Ballot-Statistics.xlsx": dict(etype="state_primary", year=2026, sheets={
        "Overall Turnout": {"registered_voters": 1, "ballots_cast": 2, "ballots_mail": 4, "ballots_early": 5,
                            "ballots_election_day": 6}},
        party={"Democratic Turnout": {"Democratic": 3}, "Republican Turnout": {"Republican": 3}}),
    "2026-state-election-turnout-statistics.xlsx": dict(etype="state_election", year=2026, sheets={
        "Overall Turnout": {"registered_voters": 1, "ballots_cast": 2, "ballots_mail": 4, "ballots_early": 5,
                            "ballots_election_day": 6}}),
}


def _sheet_rows(wb, key):
    ws = wb.worksheets[key] if isinstance(key, int) else next(w for w in wb.worksheets if w.title.strip() == key)
    return list(ws.iter_rows(values_only=True))


def _turnout_file(name: str) -> Path | None:
    for d in ("hub", "early_voting"):
        p = OUT / "soc" / d / name
        if p.exists():
            return p
    return None


def build_turnout_town(checks: list, statewide):
    import openpyxl
    import pandas as pd
    recs, party, totals = [], [], []
    for name, spec in TURNOUT_SPECS.items():
        f = _turnout_file(name)
        if f is None:
            print("  missing turnout workbook", name)
            continue
        wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
        base = dict(election_type=spec["etype"], election_date=election_date(spec["etype"], spec["year"]),
                    source_file=name,
                    source_url=f"{SOC}/divisions/elections/research-and-statistics/hub-content/{name}")
        by_town: dict[str, dict] = {}
        for sheet, cols in spec["sheets"].items():
            for r in _sheet_rows(wb, sheet):
                if not r or not isinstance(r[0], str):
                    continue
                key = r[0].strip()
                if key.upper().startswith(("STATEWIDE", "TOTAL")):
                    totals.append({**base, "sheet": str(sheet), **{c: r[i] for c, i in cols.items()}})
                    continue
                if not all(isinstance(r[i], (int, float)) or r[i] is None for i in cols.values()):
                    continue          # header rows
                if all(r[i] is None for i in cols.values()):
                    continue
                by_town.setdefault(key, {"town": key, **base}).update({c: r[i] for c, i in cols.items()})
        recs += by_town.values()
        for sheet, cols in spec.get("party", {}).items():
            for r in _sheet_rows(wb, sheet):
                if not r or not isinstance(r[0], str) or r[0].strip().upper().startswith(("STATEWIDE", "TOTAL", "CITY")):
                    continue
                for pty, i in cols.items():
                    if isinstance(r[i], (int, float)):
                        party.append({"town": r[0].strip(), **base, "party": pty, "ballots_cast": int(r[i])})
    d = _town_ids(pd.DataFrame(recs))
    for c in ["registered_voters", "ballots_cast", "ballots_absentee", "ballots_mail", "ballots_early",
              "ballots_election_day"]:
        if c not in d:
            d[c] = pd.NA
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("Int64")
    d["turnout_pct"] = (100 * d.ballots_cast / d.registered_voters).astype(float).round(4)
    # flag method columns that are identical, town by town, to an earlier workbook
    # (found: 2026 State Primary mail/early columns == 2024 State Primary)
    d["quality_flag"] = pd.NA
    files = list(dict.fromkeys(d.source_file))
    for i, f in enumerate(files):
        cur = d[d.source_file == f].set_index("town_id")
        for g in files[:i]:
            prev = d[d.source_file == g].set_index("town_id")
            same = [c for c in ["ballots_mail", "ballots_early", "ballots_election_day", "ballots_absentee"]
                    if cur[c].notna().all() and prev[c].notna().all()
                    and (cur[c].reindex(prev.index) == prev[c]).all()]
            if same:
                msg = f"{'/'.join(same)} identical for all towns to {g}; method breakdown unreliable"
                d.loc[d.source_file == f, "quality_flag"] = msg
                checks.append({"check": "turnout_method_columns_copied_from_other_election", "file": f,
                               "column": ",".join(same), "n_units": len(cur), "n_mismatch": len(cur),
                               "max_abs_diff": None, "note": msg})
    # validations
    tot = pd.DataFrame(totals)
    for f, g in d.groupby("source_file"):
        checks.append({"check": "turnout_town_count", "file": f, "column": "", "n_units": len(g),
                       "n_mismatch": int(len(g) != 351 or g.town_id.isna().any()), "max_abs_diff": None})
        t = tot[tot.source_file == f]
        for c in ["registered_voters", "ballots_cast", "ballots_absentee", "ballots_mail", "ballots_early",
                  "ballots_election_day"]:
            if c in t and t[c].notna().any() and g[c].notna().any():
                pub = float(t[c].dropna().iloc[0])
                diff = float(g[c].sum()) - pub
                checks.append({"check": "turnout_towns_sum_to_published_statewide_row", "file": f, "column": c,
                               "n_units": 1, "n_mismatch": int(diff != 0), "max_abs_diff": abs(diff)})
        sw = statewide[(statewide.election_type == g.election_type.iloc[0]) &
                       (statewide.election_date == g.election_date.iloc[0])]
        if len(sw):
            for c, sc in [("registered_voters", "registered_voters"), ("ballots_cast", "total_votes_cast")]:
                diff = float(g[c].sum()) - float(sw[sc].iloc[0])
                checks.append({"check": "turnout_towns_sum_to_turnout_statistics_xlsx", "file": f, "column": c,
                               "n_units": 1, "n_mismatch": int(diff != 0), "max_abs_diff": abs(diff)})
        parts = g[["ballots_absentee", "ballots_mail", "ballots_early", "ballots_election_day"]].sum(axis=1, min_count=1)
        dd = (parts - g["ballots_cast"]).dropna()
        checks.append({"check": "turnout_methods_sum_to_ballots_cast", "file": f, "column": "",
                       "n_units": len(dd), "n_mismatch": int((dd != 0).sum()), "max_abs_diff": float(dd.abs().max())})
    keep = ["town_id", "cousub_geoid", "town", "election_date", "election_type", "registered_voters", "ballots_cast",
            "turnout_pct", "ballots_absentee", "ballots_mail", "ballots_early", "ballots_election_day",
            "quality_flag", "source_file", "source_url"]
    write_table(d[keep].sort_values(["election_date", "town_id"]), PROC / "turnout_town")
    p = _town_ids(pd.DataFrame(party))
    pk = ["town_id", "cousub_geoid", "town", "election_date", "election_type", "party", "ballots_cast",
          "source_file", "source_url"]
    # validation: party ballots sum to total ballots by town
    m = p.groupby(["source_file", "town_id"])["ballots_cast"].sum().reset_index().merge(
        d[["source_file", "town_id", "ballots_cast"]], on=["source_file", "town_id"], suffixes=("_party", "_total"))
    for f, g in m.groupby("source_file"):
        dd = g.ballots_cast_party - g.ballots_cast_total
        checks.append({"check": "party_ballots_sum_to_total_ballots", "file": f, "column": "", "n_units": len(g),
                       "n_mismatch": int((dd != 0).sum()), "max_abs_diff": float(dd.abs().max())})
    write_table(p[pk].sort_values(["election_date", "town_id", "party"]), PROC / "turnout_town_party")
    print(f"  turnout_town: {len(d)} rows; turnout_town_party: {len(p)} rows")
    return d


# ----------------------------------------------------------- ElectionStats
ES_OFFICE = {1: "President", 3: "Governor", 6: "U.S. Senate"}


def _es_type(row) -> str:
    pp = str(row.get("party_primary") or "").strip()
    special = str(row.get("is_special") or "").strip() in ("1", "1.0")
    if pp:
        if int(row["office_id"]) == 1:
            return "presidential_primary"
        return "special_state_primary" if special else "state_primary"
    return "special_state_election" if special else "state_election"


def build_electionstats(checks: list, statewide):
    import pandas as pd
    meta = pd.read_csv(ES_ELECTIONS_FILE, dtype=str).fillna("")
    meta["election_type"] = meta.apply(_es_type, axis=1)
    meta["year"] = meta["year"].astype(int)
    meta["election_date_es"] = meta["date"]
    meta["election_date"] = [election_date(t, y) or d for t, y, d in
                             zip(meta.election_type, meta.year, meta.date)]
    # ES stores some 2000 primaries with the general-election date; record that
    for _, r in meta[meta.election_date != meta.election_date_es].iterrows():
        checks.append({"check": "electionstats_date_differs_from_calendar", "file": f"{r.election_id}",
                       "column": f"{r.election_type} {r.party_primary}", "n_units": 1, "n_mismatch": 1,
                       "max_abs_diff": None, "note": f"ES date {r.election_date_es} -> used {r.election_date}"})
    rows = []
    for _, r in meta.iterrows():
        f = OUT / "electionstats" / f"{r.election_id}_precincts.csv"
        if not f.exists():
            continue
        raw = pd.read_csv(f, dtype=str, keep_default_na=False)
        raw = raw[raw.iloc[:, 0].str.strip() != ""]
        raw = raw[~raw.iloc[:, 0].str.upper().str.startswith("TOTAL")]
        num = lambda s: pd.to_numeric(s.str.replace(",", ""), errors="coerce")
        d = pd.DataFrame({
            "election_id": r.election_id, "election_date": r.election_date, "election_type": r.election_type,
            "office": ES_OFFICE[int(r.office_id)], "party_primary": r.party_primary or None,
            "town": raw.iloc[:, 0].str.strip(),
            "ward": raw["Ward"].str.strip().replace({"-": "", "0": ""}),
            "precinct": raw["Pct"].str.strip(),
            "total_votes_cast": num(raw["Total Votes Cast"]),
            "blanks": num(raw["Blanks"]) if "Blanks" in raw else pd.NA,
        })
        d["geography_level"] = d["precinct"].map(lambda x: "precinct" if x else "town")
        tv = d["total_votes_cast"].sum()
        nt = float(r.n_total_votes) if r.n_total_votes else None
        checks.append({"check": "electionstats_precincts_sum_to_election_total", "file": r.election_id,
                       "column": "total_votes_cast", "n_units": 1, "n_mismatch": int(nt is not None and tv != nt),
                       "max_abs_diff": abs(tv - nt) if nt is not None else None})
        rows.append(d)
    es = _town_ids(pd.concat(rows, ignore_index=True))
    es["town_id"] = es["town_id"].astype("Int64")
    keep = ["election_id", "election_date", "election_type", "office", "party_primary", "geography_level",
            "town_id", "cousub_geoid", "town", "ward", "precinct", "total_votes_cast", "blanks"]
    es = es[keep].sort_values(["election_date", "office", "party_primary", "town_id", "ward", "precinct"],
                              na_position="first")
    write_table(es, PROC / "electionstats_votes_cast_precinct")
    town = es.groupby(["election_id", "election_date", "election_type", "office", "party_primary", "town_id",
                       "cousub_geoid"], dropna=False)[["total_votes_cast", "blanks"]].sum(min_count=1).reset_index()
    write_table(town, PROC / "electionstats_votes_cast_town")
    # statewide comparison to the official turnout table (top-of-ticket office per election;
    # primaries: sum over parties)
    st = es.groupby(["election_date", "election_type", "office"])["total_votes_cast"].sum().reset_index()
    for _, r in st.iterrows():
        sw = statewide[(statewide.election_type == r.election_type.replace("special_", "x")) &
                       (statewide.election_date == r.election_date)]
        if len(sw):
            diff = float(r.total_votes_cast - sw.total_votes_cast.iloc[0])
            checks.append({"check": "electionstats_office_total_vs_turnout_statistics_xlsx",
                           "file": f"{r.election_date} {r.election_type}", "column": r.office, "n_units": 1,
                           "n_mismatch": int(diff != 0), "max_abs_diff": abs(diff)})
    print(f"  electionstats: {len(es)} precinct/town rows, {es.election_id.nunique()} contests")


# ------------------------------------------------- statewide enrollment history
OTHER_PARTY = {"LIB": "libertarian", "GRN": "green_rainbow", "GRN-RNB": "green_rainbow", "RNB": "green_rainbow",
               "WRK": "working_families", "UIP": "united_independent", "REF": "reform", "IVP": "independent_voters",
               "UWS": "united_we_stand", "AMERICAN": "american", "AMR": "american"}


def build_statewide_history(checks: list, state):
    import pandas as pd
    f = OUT / "wayback" / "enridx_20181111.htm"
    if not f.exists():
        return
    t = pd.read_html(f)[0]
    t.columns = ["period", "registered_total", "democratic", "republican", "other_parties_published",
                 "political_designations", "unenrolled"]
    t = t[t["period"].astype(str).str.match(r"^(\w+\.?\s*)?\d{4}$")].copy()
    t["year"] = t["period"].astype(str).str[-4:].astype(int)
    t["month"] = t["period"].astype(str).str.extract(r"^(\w+)\.?\s")[0]
    for c in OTHER_PARTY.values():
        t[c] = pd.NA
    for i, txt in t["other_parties_published"].items():
        if isinstance(txt, str):
            for lab, num in re.findall(r"([A-Z][A-Z.\- ]*?)\.?\s*([\d,]+)", txt.replace(";", " ")):
                key = re.sub(r"[^A-Z]", "", lab.split()[-1] if lab.split() else lab)
                key = {"GRNRNB": "GRN-RNB"}.get(key, key)
                col = OTHER_PARTY.get(key)
                if col:
                    t.at[i, col] = int(num.replace(",", ""))
    t["source_file"] = f.name
    t["source_url"] = "https://web.archive.org/web/20181111184314/http://www.sec.state.ma.us/ele/eleenr/enridx.htm"
    write_table(t, PROC / "enrollment_statewide_history")
    # compare with PDF statewide totals (same month/year)
    s = state.copy()
    s["year"] = s["as_of_date"].str[:4].astype(int)
    s["month"] = pd.to_datetime(s["as_of_date"]).dt.strftime("%b")
    m = s.merge(t, on=["year", "month"], suffixes=("_pdf", "_hist"))
    for _, r in m.iterrows():
        diff = float(r.registered_total_pdf) - float(r.registered_total_hist)
        checks.append({"check": "pdf_state_total_vs_wayback_history_table", "file": r.source_file_pdf if "source_file_pdf" in r else r.as_of_date,
                       "column": "registered_total", "n_units": 1, "n_mismatch": int(diff != 0),
                       "max_abs_diff": abs(diff)})
    print(f"  statewide history: {len(t)} rows")


def build() -> None:
    import pandas as pd
    PROC.mkdir(parents=True, exist_ok=True)
    checks: list = []
    build_enrollment(checks)
    sw = build_turnout_statewide(checks)
    build_turnout_town(checks, sw)
    if ES_ELECTIONS_FILE.exists():
        build_electionstats(checks, sw)
    state = pd.read_csv(PROC / "enrollment_state.csv", dtype={"as_of_date": str})
    build_statewide_history(checks, state)
    c = pd.DataFrame(checks)
    write_table(c, PROC / "validation_checks")
    bad = c[c.n_mismatch > 0]
    print(f"  validation: {len(c)} checks, {len(bad)} with mismatches")
    if len(bad):
        print(bad.groupby("check").size().to_string())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-electionstats", action="store_true")
    ap.add_argument("--skip-wayback", action="store_true")
    ap.add_argument("--no-fetch", action="store_true", help="only rebuild processed tables")
    a = ap.parse_args()
    if not a.no_fetch:
        fetch_soc()
        if not a.skip_wayback:
            fetch_wayback()
        if not a.skip_electionstats:
            fetch_electionstats()
    build()


if __name__ == "__main__":
    main()
