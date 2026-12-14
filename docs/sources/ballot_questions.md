# Ballot questions — PD43+ (ElectionStats) and the Secretary of the Commonwealth's archive

**Scripts:** `scripts/fetch_ballot_questions.py` → `scripts/process_ballot_questions.py`
(the processor reuses the CSV parser in `process_electionstats.py`).

## Sources and URL patterns

| Purpose | URL |
|---|---|
| Search by type (2000–2026) | `https://electionstats.state.ma.us/ballot_questions/search/year_from:2000/year_to:2026/type:{is_amendment,is_initiative_petition,is_referendum,is_non_binding,is_county,is_local}` |
| Search by year, all types (completeness guard) | `.../ballot_questions/search/year_from:{y}/year_to:{y}` |
| Question page (embedded JSON: full question, alias, summary, type flags, date, district/locality, totals) | `.../ballot_questions/view/{question_id}/` |
| Municipal / precinct CSV | `.../ballot_questions/download/{question_id}/precincts_include:{0,1}/` |
| SoS statewide-measure archive (1919–2022) | `https://www.sec.state.ma.us/divisions/elections/research-and-statistics/balmresults.htm` (+ index page `statewide-ballot-questions-1919-2022.htm`) |
| *Information for Voters* booklets (official question text, summaries, arguments) | Internet Archive snapshots of `sec.state.ma.us/ele/elepdf/IFV_{year}.pdf` → `data/raw/sos_ballot_measures/ifv/` |

## Coverage — 922 questions, 2000–2026, all downloaded

| Year | Statewide | Non-binding public policy (legislative district) | Local | County |
|---|---|---|---|---|
| 2000 | 8 | 20 | 10 | 2 |
| 2002 | 3 | 57 | 40 | 1 |
| 2004 | 0 | 80 | 25 | 0 |
| 2006 | 3 | 43 | 37 | 1 |
| 2008 | 3 | 40 | 31 | 1 |
| 2010 | 3 | 44 | 26 | 2 |
| 2012 | 3 | 81 | 34 | 1 |
| 2014 | 4 | 55 | 30 | 0 |
| 2016 | 4 | 1 | 0 | 0 |
| 2018 | 3 | 13 | 21 | 0 |
| 2020 | 2 | 38 | 0 | 0 |
| 2022 | 4 | 40 | 20 | 0 |
| 2024 | 5 | 12 | 31 | 1 |
| 2026 | 9 | 15 | 14 | 1 |
| **Total** | **54** | **539** | **319** | **10** |

* `scope` is derived: `statewide` (location "Statewide", incl. the 2002 statewide advisory Q3 on public campaign
  financing), `legislative_district` (non-binding public-policy questions, placed by petition in state
  representative/senate districts — usually 1–5 towns, max 52), `local` (one municipality), `county`.
* **Local questions are only those that appeared on state election ballots** (state primaries/generals).
  Questions decided at town meetings or municipal elections (most Prop 2½ overrides, CPA adoptions, debt
  exclusions) are *not* in PD43+ and were not collected.
* Precinct-level results: 882 of 922 (all years except 2000).
* Statewide questions cover all 351 towns in every year.
* 2026 statewide questions (9) were posted in November 2026; treat as subject to revision.

## Processed files (`data/processed/ballot_questions/`)

| File | Grain | Notes |
|---|---|---|
| `ballot_questions_index` | question | `question_id`, year, date, `question_number`, `scope`, `types`, `location_label`, `question` (ballot wording), `question_alias` (petition letter + short title, e.g. "C - Unionize Transportation Network Drivers"), `summary`, `question_text_search`, `n_yes/n_no/n_blank/n_total` (official), `n_localities`, `localities`, `precinct_level_available`, validation flags |
| `ballot_questions_municipal_long` | question × town × response | `town_id`, `cousub_geoid`, `choice` ∈ Yes/No/Blanks/Total Votes Cast, `votes` |
| `ballot_questions_municipal_wide` | question × town | `yes`, `no`, `blanks`, `total_votes_cast`, `pct_yes_of_yes_no` (simple share; no modelling) |
| `ballot_questions_precinct_long` (parquet + csv.gz) | question × precinct × response | + `ward`, `precinct`, `precinct_key` |
| `sos_statewide_measures_archive.csv` | statewide measure (2000–2022) | as published on the SoS archive: title, type, outcome, yes/no/blanks, statewide total ballots cast at that election |
| `ballot_questions_validation.csv` | question × check | |
| `ifv_text/IFV_<year>_English_wayback.txt` (+ `_index.csv`) | booklet | plain text of *Information for Voters* (official wording, summaries, pro/con arguments), page-marked; 2000, 2004, 2006, 2008, 2014, 2018, 2020 |

Question wording on ballots: "Yes"/"No" semantics differ by question (a "Yes" on a repeal referendum
keeps the law in some years and repeals it in others) — always read `question`/`summary` before coding direction.

## Validation

| Check | Pass |
|---|---|
| Σ town rows = file TOTALS row | 921 / 922 |
| Σ town rows = official totals in question metadata | 921 / 922 |
| Σ precincts = town row (per town × response) | 879 / 882 |
| Statewide totals = SoS archive (2000–2022) | 43 / 45 |
| Town-level Yes/No/Blanks = MEDSL precinct file (independent source; MEDSL has MA questions only for 2020) | 2 / 2 (all 351 towns identical) |

Exceptions:
* **2000 Question 3** (id 6025): town rows sum to 1,276,596 Yes / 1,328,268 No vs. 1,276,708 / 1,328,374 official (−112 / −106; 223 ballots short) — 2000 is municipal-level only, so the gap cannot be localised.
* Three 2010 statewide questions: 2 precinct cells differ from the town row.
* SoS archive vs. PD43+: 2014 Q4 Yes 1,256,941 (archive) vs 1,256,841 (PD43+); 2010 Q2 No 1,254,795 vs 1,254,759.
  PD43+ town rows sum to the PD43+ figure in both cases, so the archive values look like transcription errors.

## Access problems

* `www.sec.state.ma.us` rate-limits bursts with HTTP 403. `balm-overview.htm` and `balm-question.htm` were
  obtained on retry; `information-for-voters-2026.htm` and `2026-ballot-questions.htm` (and hence the 2026
  booklet PDFs) were refused on every attempt and are **left out**. 2026 question wording and summaries are
  still available from PD43+ (`question`, `summary` in the index).
* *Information for Voters*: older editions are no longer on sec.state.ma.us. Wayback snapshots were found for
  2000, 2004, 2006, 2008, 2014, 2018 and 2020. The 2016 snapshot was truncated (exactly 1 MiB, unreadable)
  and was deleted. No snapshot was found for 2002, 2010, 2012, 2022 or 2024. The 2026 booklet is linked from
  the 2026 page, which was blocked (left out).
