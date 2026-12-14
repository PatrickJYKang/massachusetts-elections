"""Download every ballot question recorded in ElectionStats (PD43+) for 2000-2026 --
statewide (constitutional amendments, initiative petitions, referenda), non-binding
public-policy questions (state representative / senate districts), county and local
questions -- plus the Secretary of the Commonwealth's statewide ballot-measure
archive and "Information for Voters" booklets.

Raw outputs (never modified):
  data/raw/electionstats/ballot_questions/search/{type_<t>,year_<y>}.html  search results (official totals, type, location)
  data/raw/electionstats/ballot_questions/view/<qid>.html                   question page (embedded JSON: text, alias, summary, date, district)
  data/raw/electionstats/ballot_questions/{municipal,precinct}/<qid>.csv    returns
  data/raw/sos_ballot_measures/*.htm                                        SoS archive (1919-2022 statewide measures)
  data/raw/sos_ballot_measures/ifv/*.pdf                                    Information for Voters booklets

Run:  uv run python scripts/fetch_ballot_questions.py
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from common import RAW, SESSION, download

BASE = "https://electionstats.state.ma.us"
SOS = "https://www.sec.state.ma.us/divisions/elections"
YEARS = range(2000, 2027)
TYPES = ["is_amendment", "is_initiative_petition", "is_referendum", "is_non_binding", "is_county", "is_local"]
OUT = RAW / "electionstats" / "ballot_questions"
SRC = "electionstats/ballot_questions"


def ids_in(p):
    return set(re.findall(r'href="/ballot_questions/view/(\d+)/"', p.read_text(errors="replace"))) if p else set()


def search_all():
    ids = set()
    for t in TYPES:
        url = f"{BASE}/ballot_questions/search/year_from:{YEARS[0]}/year_to:{YEARS[-1]}/type:{t}"
        ids |= ids_in(download(url, OUT / "search" / f"type_{t}.html", SRC, min_bytes=10_000))
    # per-year, all types: guards against any result cap and catches untyped questions
    for y in YEARS:
        url = f"{BASE}/ballot_questions/search/year_from:{y}/year_to:{y}"
        ids |= ids_in(download(url, OUT / "search" / f"year_{y}.html", SRC, min_bytes=10_000))
    return sorted(ids, key=int)


def one(q):
    download(f"{BASE}/ballot_questions/view/{q}/", OUT / "view" / f"{q}.html", SRC, min_bytes=10_000, sleep=0.1)
    download(f"{BASE}/ballot_questions/download/{q}/precincts_include:0/", OUT / "municipal" / f"{q}.csv", SRC, min_bytes=30, sleep=0.1)
    download(f"{BASE}/ballot_questions/download/{q}/precincts_include:1/", OUT / "precinct" / f"{q}.csv", SRC, min_bytes=30, sleep=0.1)


def pdf_ok(path) -> bool:
    try:
        import pdfplumber
        with pdfplumber.open(path) as doc:
            return len(doc.pages) > 0
    except Exception:
        return False


def sos_archive():
    d = RAW / "sos_ballot_measures"
    for page in ["statewide-ballot-questions-1919-2022", "balmresults", "balm-overview", "balm-question",
                 "information-for-voters-2026", "2026-ballot-questions"]:
        # sec.state.ma.us rate-limits bursts with HTTP 403; space requests out
        download(f"{SOS}/research-and-statistics/{page}.htm", d / f"{page}.htm", "sos_ballot_measures",
                 min_bytes=5_000, sleep=20, retries=6)
    # Information for Voters booklets: current one is linked from the 2026 page; older
    # editions are not on sec.state.ma.us any more -> try the Internet Archive.
    ifv_page = d / "information-for-voters-2026.htm"
    page = ifv_page.read_text(errors="replace") if ifv_page.exists() else ""
    for href in sorted(set(re.findall(r'href="([^"]*information-for-voters[^"]*\.pdf)"', page))):
        name = href.rsplit("/", 1)[-1].replace(" ", "_")
        download("https://www.sec.state.ma.us" + href.replace(" ", "%20"), d / "ifv" / name, "sos_ballot_measures", min_bytes=10_000, sleep=20, retries=6)
    for y in range(2000, 2026, 2):
        for cand in [f"www.sec.state.ma.us/ele/elepdf/IFV_{y}.pdf", f"www.sec.state.ma.us/ele/elepdf/IFV{y}.pdf",
                     f"www.sec.state.ma.us/divisions/elections/download/information-for-voters/archive/IFV_{y} English.pdf"]:
            try:
                r = SESSION.get("https://archive.org/wayback/available", params={"url": cand}, timeout=30)
                snap = r.json().get("archived_snapshots", {}).get("closest", {})
            except Exception as e:  # archive.org offline / rate limited
                snap = {}
            if snap.get("available") and snap.get("status") == "200":
                raw_url = re.sub(r"/(\d{14})/", r"/\1id_/", snap["url"])  # id_ = original bytes
                dest = d / "ifv" / f"IFV_{y}_English_wayback.pdf"
                if download(raw_url, dest, "sos_ballot_measures/wayback", min_bytes=10_000):
                    if pdf_ok(dest):
                        break
                    dest.unlink()  # truncated snapshot (e.g. 2016: cut at exactly 1 MiB) -> treat as unavailable
                    print(f"discarded unreadable snapshot {raw_url}")


def main():
    ids = search_all()
    print("ballot questions found:", len(ids))
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(one, ids))
    sos_archive()


if __name__ == "__main__":
    main()
