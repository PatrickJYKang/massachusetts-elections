"""Download official Massachusetts election returns from the Secretary of the
Commonwealth's ElectionStats system ("PD43+", https://electionstats.state.ma.us).

For every election matching OFFICES x STAGES in 2000-2026 this saves, unmodified:
  data/raw/electionstats/search/<office>_<stage>.html      search results (official statewide totals)
  data/raw/electionstats/view/<id>.html                    election page (embedded JSON metadata: date, special, totals)
  data/raw/electionstats/municipal/<id>.csv                city/town-level returns
  data/raw/electionstats/precinct/<id>.csv                 ward/precinct-level returns
Ballot questions are fetched by fetch_ballot_questions.py.

Run:  uv run python scripts/fetch_electionstats.py
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from common import RAW, download

BASE = "https://electionstats.state.ma.us"
YEARS = (2000, 2026)
OFFICES = {  # ElectionStats office_id -> label
    1: "President", 6: "U.S. Senate", 3: "Governor", 4: "Lieutenant Governor",
    12: "Attorney General", 45: "Secretary of the Commonwealth", 53: "Treasurer",
    90: "Auditor", 5: "U.S. House",
}
STAGES = ["Democratic", "General", "Republican"]
OUT = RAW / "electionstats"
SRC = "electionstats"


def search(office_id: int, stage: str):
    url = f"{BASE}/elections/search/year_from:{YEARS[0]}/year_to:{YEARS[1]}/office_id:{office_id}/stage:{stage}"
    p = download(url, OUT / "search" / f"office{office_id}_{stage}.html", SRC, min_bytes=10_000)
    ids = sorted(set(re.findall(r'id="election-id-(\d+)"', p.read_text(errors="replace")))) if p else []
    return ids


def fetch_election(eid: str):
    download(f"{BASE}/elections/view/{eid}/", OUT / "view" / f"{eid}.html", SRC, min_bytes=10_000, sleep=0.1)
    download(f"{BASE}/elections/download/{eid}/precincts_include:0/", OUT / "municipal" / f"{eid}.csv", SRC, min_bytes=50, sleep=0.1)
    download(f"{BASE}/elections/download/{eid}/precincts_include:1/", OUT / "precinct" / f"{eid}.csv", SRC, min_bytes=50, sleep=0.1)


def main():
    all_ids = set()
    for oid in OFFICES:
        for st in STAGES:
            ids = search(oid, st)
            print(f"{OFFICES[oid]:32s} {st:11s} {len(ids):4d} elections")
            all_ids |= set(ids)
    print("total elections:", len(all_ids))
    with ThreadPoolExecutor(3) as ex:  # be polite: 3 concurrent requests
        list(ex.map(fetch_election, sorted(all_ids)))
    # ballot questions: see fetch_ballot_questions.py


if __name__ == "__main__":
    main()
