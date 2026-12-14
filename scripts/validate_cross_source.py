"""Cross-source validation: PD43+ (official) town-level returns vs. MEDSL precinct files
aggregated to towns, for the two leading candidates of each contest.

Output: docs/CROSS_SOURCE_VALIDATION.csv
Run:    uv run python scripts/validate_cross_source.py
"""
from __future__ import annotations

import pandas as pd

from common import PROCESSED, ROOT

CONTESTS = [  # (year, PD43+ office, PD43+ stage, MEDSL file, MEDSL office, MEDSL party filter)
    *[(y, "President", "General Election", "general", "US PRESIDENT", None) for y in (2016, 2020, 2024)],
    *[(y, "U.S. Senate", "General Election", "general", "US SENATE", None) for y in (2018, 2020, 2024)],
    *[(y, "Governor", "General Election", "general", "GOVERNOR", None) for y in (2018, 2022)],
    (2016, "President", "Democratic Primary", "primary", "US PRESIDENT", "DEMOCRAT"),
    (2016, "President", "Republican Primary", "primary", "US PRESIDENT", "REPUBLICAN"),
    (2018, "Governor", "Democratic Primary", "primary", "GOVERNOR", "DEMOCRAT"),
    (2018, "Lieutenant Governor", "Democratic Primary", "primary", "LIEUTENANT GOVERNOR", "DEMOCRAT"),
    (2018, "Secretary of the Commonwealth", "Democratic Primary", "primary", "SECRETARY OF STATE", "DEMOCRAT"),
]


def main():
    m = pd.read_parquet(PROCESSED / "elections/returns_municipal_long.parquet")
    med = {"general": pd.read_parquet(PROCESSED / "medsl/ma_precinct_general_2016_2024.parquet"),
           "primary": pd.read_parquet(PROCESSED / "medsl/ma_precinct_primary_2016_2018.parquet")}
    rows = []
    for y, off, stage, f, mo, party in CONTESTS:
        a = m[(m.year == y) & (m.office == off) & (m.stage == stage) & (m.choice_type == "candidate")]
        b = med[f]
        b = b[(b.year == y) & (b.office == mo)]
        if party:
            b = b[b.party_simplified.astype(str).str.upper().str.startswith(party[:5])]
        if a.empty or b.empty:
            rows.append(dict(year=y, office=off, stage=stage, status="not comparable (missing in one source)"))
            continue
        top_a = a.groupby("choice").votes.sum().nlargest(2)
        top_b = b.groupby("candidate").votes.sum().nlargest(2)
        for (ca, va), (cb, vb) in zip(top_a.items(), top_b.items()):
            ta = a[a.choice == ca].groupby("town_id").votes.sum()
            tb = b[b.candidate == cb].groupby("town_id").votes.sum()
            d = ta.sub(tb, fill_value=0)
            rows.append(dict(year=y, office=off, stage=stage, pd43_candidate=ca, medsl_candidate=cb,
                             pd43_votes=va, medsl_votes=vb, towns_compared=len(d),
                             towns_differing=int((d.abs() > 0).sum()), max_abs_town_diff=float(d.abs().max()),
                             status="match" if (d.abs() == 0).all() else "differs"))
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "docs/CROSS_SOURCE_VALIDATION.csv", index=False)
    print(out.to_string())


if __name__ == "__main__":
    main()
