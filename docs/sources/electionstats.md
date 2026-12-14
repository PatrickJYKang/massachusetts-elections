# Election returns — Massachusetts Secretary of the Commonwealth, ElectionStats ("PD43+")

**Source:** https://electionstats.state.ma.us (Elections Division, Office of the Secretary of the Commonwealth).
PD43+ is the online successor of the printed *Public Document 43* ("Massachusetts Election Statistics"),
the Commonwealth's official certified returns.

**Scripts:** `scripts/fetch_electionstats.py` (download) → `scripts/process_electionstats.py` (parse + validate).

## URL patterns used

| Purpose | URL |
|---|---|
| Search (one per office × stage) | `/elections/search/year_from:2000/year_to:2026/office_id:{id}/stage:{Democratic,Republican,General}` |
| Election page (embedded JSON metadata: date, special flag, totals) | `/elections/view/{election_id}/` |
| Municipal CSV | `/elections/download/{election_id}/precincts_include:0/` |
| Precinct CSV | `/elections/download/{election_id}/precincts_include:1/` |

Office ids: 1 President, 6 U.S. Senate, 3 Governor, 4 Lieutenant Governor, 12 Attorney General,
45 Secretary of the Commonwealth, 53 Treasurer, 90 Auditor, 5 U.S. House.

## Coverage (580 elections, 2000–2026, all downloaded, 0 failures)

| Office | Dem. primary | General | Rep. primary |
|---|---|---|---|
| President | 7 (2000–2024) | 7 | 7 |
| U.S. Senate (incl. 2009/2010 and 2013 specials) | 12 | 12 | 11 |
| Governor | 7 (2002–2026) | 7 (ticket incl. Lt. Gov.) | 7 |
| Lieutenant Governor | 7 | 0 — elected on the Governor ticket in the general | 7 |
| Attorney General, Secretary, Treasurer, Auditor | 7 each | 7 each | 7 each |
| U.S. House (all districts; incl. 2007 MA-5 special) | 135 | 135 | 135 |

* Precinct-level results: available for **541 of 580** elections — every election from 2002 onward.
  All **2000** files (and 2001 special) are municipal-level only (precinct CSV repeats town rows).
* Statewide elections: every one has all **351** municipalities.
* U.S. House: municipal rows cover only the part of a town inside the district (towns split between districts appear in several districts' files with partial totals).
* Latest data: 2026 general results were posted to PD43+ on 2026-11-20; treat as subject to revision.

## Processed files (`data/processed/elections/`)

| File | Grain | Key columns |
|---|---|---|
| `elections_index` | election | `election_id`, year, `date` (corrected), `date_pd43` (as published), office, district, stage, is_special, n_towns, `precinct_level_available`, n_candidates (candidate columns incl. write-ins), validation flags, `wide_file` |
| `official_candidate_totals` | election × choice | statewide/district totals as published on PD43+ search pages; `is_winner`; `party_or_note` (e.g. "Write-In") |
| `returns_municipal_long` | election × town × choice | `town_id`, `cousub_geoid`, `town` (as published), `choice`, `choice_type` (candidate / all_others / blanks / no_preference / total_votes_cast / no_nomination), `party` (general elections only), `votes` |
| `returns_precinct_long` (parquet + csv.gz) | election × ward/precinct × choice | as above + `ward`, `precinct`, `precinct_key` = `town_id|ward|precinct` |
| `wide/<year>_<office>_<stage>[_<district>][_special]_<id>_municipal.csv` | one file per election | towns × candidates, with `town_id`, `cousub_geoid` |
| `validation_report.csv` | election × check | see below |

`Total Votes Cast` = ballots cast in that primary/general for that office (= candidates + All Others + Blanks [+ No Preference]).
In presidential primaries "No Preference" is a ballot option. In primaries, unenrolled voters may choose either party's ballot.

## Validation (see `validation_report.csv`)

| Check | Pass |
|---|---|
| Σ town rows = file TOTALS row | 573 / 580 |
| Σ town rows = official totals on PD43+ search page | 573 / 580 |
| Σ town "Total Votes Cast" = election JSON `n_total_votes` | 580 / 580 |
| Σ precincts = town row, per town × choice | 506 / 541 |
| Candidates + others + blanks = Total Votes Cast, per town | 572 / 580 |
| Statewide election has all 351 towns | 175 / 175 |
| Per-town Total Votes Cast identical across all statewide offices on the same ballot | 144 / 144 |

### Known source inconsistencies (not corrected — town rows retained as published)

* **Published TOTALS rows that do not add up** (town rows are internally consistent and agree with the
  other offices on the same ballot, so the town-level data is the reliable layer):
  2014 Treasurer Dem. primary (TOTALS row components sum to 534,073 vs. its own Total Votes Cast 556,092; town rows give Goldberg 202,819 vs. 194,061 published);
  2006 Governor Dem. primary (Patrick 453,306 by towns vs. 452,229 published);
  2006 U.S. House 6th Dem. and Rep. primaries; 2014 AG general (All Others/Blanks split);
  2000 President Dem. primary (All Others 4,059 vs 4,073); 2000 President Rep. primary (Bauer 1,094 vs 1,745; McCain 325,944 vs 325,297).
* **Precinct vs. town mismatches**: 35 elections (mostly 2006 and 2010) with 2–6 town × choice cells
  differing by a few votes (e.g. Dartmouth, 2010 AG Dem. primary: All Others 27 vs 28, Blanks 1,308 vs 1,306).
* **Rows whose components don't sum to the total**: 8 elections, 1–4 towns each, except 2000 U.S. House 4th general (36 towns).
* **Dates**: PD43+ stores the 2000 Democratic primaries and the 2000 Republican congressional/Senate
  primaries with the general-election date (2000-11-07). `date` corrects these to 2000-03-07 (presidential)
  and 2000-09-19 (state primary; date from the statutory calendar — verify against the printed 2000 PD43);
  `date_pd43` keeps the published value and `date_corrected` flags the rows.
* **Search-page labels**: general-election presidential/gubernatorial totals on search pages use ticket names
  ("Obama and Biden"); file columns use the top-of-ticket name. Matching was done on vote counts.
* **Town names**: some files abbreviate compass prefixes ("E. Longmeadow", "N. Attleborough"); all names
  resolve to the 351 MassGIS towns via `common.norm_town`.

## Missing / not collected

* State legislative, Governor's Council, county and party-committee contests (available in PD43+ with
  the same URL pattern; add office ids to `OFFICES` to collect).
* Minor-party primaries (Green-Rainbow, Libertarian, etc.).
* Registered voters and total ballots cast (all offices) are not in these CSVs — see `registration_turnout.md`.
