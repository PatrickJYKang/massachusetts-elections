# Voter registration, party enrollment and turnout (Massachusetts, 2000–2026)

Script: `scripts/fetch_registration_turnout.py` (fetch + build; `--no-fetch` rebuilds
processed tables from raw files only; `--skip-wayback`, `--skip-electionstats`).
PDF parsing: `scripts/parse_registration_pdfs.py` (pdfplumber for text PDFs;
`pdftoppm` + `tesseract` OCR for the two scanned 2004 PDFs, OCR text cached in
`data/processed/registration_turnout/ocr_text/`).
Run: `uv run python scripts/fetch_registration_turnout.py`. Downloads go through
`common.download()` (skip-if-present, sha256 in `data/raw/_manifest.csv`).
Access date for all sources: 2026-12-10.

Raw: `data/raw/registration_turnout/`
- `soc/pages/` – the four SOC index pages (registration-statistics, voter-turnout-statistics,
  early-voting-statistics, statistics-hub)
- `soc/enrollment_pdfs/` – 34 enrollment-breakdown PDFs (2004–2025)
- `soc/enrollment_html/` – accessible HTML versions of 2024/2025 breakdowns (not parsed; PDFs used)
- `soc/turnout/Voter-Turnout-Statistics.xlsx`
- `soc/early_voting/` – 10 early/absentee/mail workbooks (same bytes as the hub copies)
- `soc/hub/` – 35 Election Data & Statistics Hub workbooks (registration 2012–2026, turnout 2016–2026)
- `wayback/` – 12 Internet Archive captures (see below)
- `electionstats/` – `views/<id>.html`, `<id>_precincts.csv`, `_election_ids.csv` (103 contests)

Processed: `data/processed/registration_turnout/` (each as .csv + .parquet)

## Coverage

| Table | Geography | Dates | Rows |
|---|---|---|---|
| enrollment_town | 351 municipalities | 36 snapshots: 2004 PP, 2004 SE, 2006 SP/SE, 2008 PP/SE, 2010 SP/SE, 2012 PP/SP/SE, 2013 special SP/SE, 2014 SP/SE, Feb 2015, 2016 PP/SP/SE, Feb 2017, 2018 SP/SE, Feb 2019, 2020 PP/SP/SE, Feb 2021, 2022 SP/SE, Feb 2023, 2024 PP/SP/SE, Feb 2025, 2026 SP/SE | 12,636 |
| enrollment_county | 14 counties | same 36 | 504 |
| enrollment_state | statewide | same 36 | 36 |
| enrollment_precinct | ward/precinct (2,173–2,388 per file) | 22 snapshots 2012 SE – 2026 SE (hub) | 49,730 |
| enrollment_statewide_history | statewide | 72 periods 1948 – Oct 2018 (incl. Feb/Aug/Oct 2000, Aug/Oct 2002, which have no town data) | 72 |
| turnout_statewide | statewide | 1948–2026 (2000+: 7 PP, 13 SE 2000–2024, 14 SP 2000–2026) | 98 |
| turnout_town | 351 municipalities | 12 elections: 2016 SE, 2018 SE, 2020 PP/SP/SE, 2022 SP/SE, 2024 PP/SP/SE, 2026 SP/SE | 4,212 |
| turnout_town_party | municipality × party | primaries 2020 PP, 2022 SP, 2024 PP, 2024 SP, 2026 SP | 4,563 |
| electionstats_votes_cast_precinct | precinct (town-level for 2000) | 37 election dates 2000–2026, 103 contests (President/Governor/US Senate, generals + each party primary) | 212,873 |
| electionstats_votes_cast_town | municipality | same | 36,152 |
| validation_checks | – | – | 798 |

Abbreviations: PP presidential primary, SP state primary, SE state (general) election.

### Missing / not available
- Town-level enrollment 2000–2003, 2005, 2007, 2009, 2011: no town report on the live
  SOC page or in Wayback captures of the 2000/2002 election index pages (`ele00idx`, `ele02idx`
  list only the Information for Voters booklet and Return of Votes, which has no registration).
  2008 SP, 2010-01-19 special SE and 2009 special SP have no enrollment report. Statewide
  totals for some of these dates are in `enrollment_statewide_history`.
- Precinct enrollment before the Oct 2012 snapshot: none found.
- Municipal turnout (registered + ballots) before 2016: not published by SOC as a table.
  Proxy: ElectionStats top-of-ticket "Total Votes Cast" (see below).
- 2026 State Election is absent from Voter-Turnout-Statistics.xlsx (statewide); municipal 2026 SE
  turnout is present from the hub workbook.
- Active/inactive split: no SOC report publishes it. `registered_active` and
  `registered_inactive` are all NA. Per SOC's (archived 2015) inactive-voters page, inactive
  voters remain registered and may vote; published registration totals are therefore read as
  including inactive voters, but no source states this explicitly for the counts.

## Schemas

Common keys: `town_id` (MassGIS 1–351), `cousub_geoid`, `town` (crosswalk name).
All municipal tables have 0 null `town_id`.

**enrollment_town / enrollment_county / enrollment_state**: `town_id, cousub_geoid, town`
(town only), `county`, `as_of_date` (registration deadline printed on the report), `election_type`
(presidential_primary, state_primary, state_election, special_state_primary,
special_state_election, february_1), `election_date` (blank for february_1),
`registered_total`, `registered_active`, `registered_inactive` (NA), `precincts`,
party columns as published: `democratic, republican, unenrolled, libertarian, green_rainbow,
united_independent, working_families, political_designations, other` (NA when that report
did not list the party), harmonised `harm_dem, harm_rep, harm_unenrolled, harm_other`
(`harm_other = registered_total − D − R − U`), `parties_reported`, `source`, `source_file`,
`source_url`, `ocr_repaired_cells` (2004 only).

**enrollment_precinct**: `town_id, cousub_geoid, town, county, ward, precinct, as_of_date,
as_of_date_basis, election_type, election_date, registered_total, democratic, republican,
unenrolled, libertarian, green_rainbow, united_independent, other, harm_*, source_file, source_url`.
Hub workbooks do not print the as-of date; it is assigned from the enrollment PDF with the
identical statewide total (20 of 22 files) or, for 2026 SP/SE, set to election date − 10 days
(`as_of_date_basis` records which).

**enrollment_statewide_history**: `period` (as printed, e.g. "Oct. 2012"), `year, month,
registered_total, democratic, republican, unenrolled, political_designations,
other_parties_published` (text as printed) plus parsed `libertarian, green_rainbow,
working_families, united_independent, reform, independent_voters, united_we_stand, american`.

**turnout_statewide**: `election_type, year, election_date, registered_voters, total_votes_cast,
turnout_pct_published, turnout_pct_computed, source_file, source_url`.
Workbook gives year only; `election_date` assigned from the election calendar in the script.

**turnout_town**: `town_id, cousub_geoid, town, election_date, election_type, registered_voters,
ballots_cast, turnout_pct (computed), ballots_absentee (2016–2020 PP), ballots_mail (2020+),
ballots_early, ballots_election_day, quality_flag, source_file, source_url`.

**turnout_town_party**: `town_id, cousub_geoid, town, election_date, election_type, party,
ballots_cast, source_file, source_url`.

**electionstats_votes_cast_precinct**: `election_id, election_date, election_type, office,
party_primary, geography_level (precinct|town), town_id, cousub_geoid, town, ward, precinct,
total_votes_cast, blanks`. `electionstats_votes_cast_town` aggregates to town.

**validation_checks**: `check, file, column, n_units, n_mismatch, max_abs_diff, note`.

## Sources and URLs

- Registration Statistics page: https://www.sec.state.ma.us/divisions/elections/research-and-statistics/registration-statistics.htm
  - PDFs 2004–2021: `https://www.sec.state.ma.us/divisions/elections/download/registration/<file>.pdf`
  - PDFs 2022–2025: `https://www.sec.state.ma.us/divisions/elections/download/research-and-statistics/<file>.pdf`
  (exact URL per row in `source_url`).
- Voter Turnout Statistics page: https://www.sec.state.ma.us/divisions/elections/research-and-statistics/voter-turnout-statistics.htm
  → https://www.sec.state.ma.us/divisions/elections/download/statistics/Voter-Turnout-Statistics.xlsx
- Early Voting Statistics page: https://www.sec.state.ma.us/divisions/elections/research-and-statistics/early-voting-statistics.htm
- Election Data & Statistics Hub: https://www.sec.state.ma.us/divisions/elections/research-and-statistics/statistics-hub.htm
  → `https://www.sec.state.ma.us/divisions/elections/research-and-statistics/hub-content/<file>.xlsx`
  (not linked from the registration page; found through a Wayback CDX query).
- ElectionStats: https://electionstats.state.ma.us/ — search
  `/elections/search/year_from:Y/year_to:Y/office_id:O/stage:{General|Primaries}`
  (O = 1 President, 3 Governor, 6 US Senate), view `/elections/view/<id>/`,
  precinct CSV `/elections/download/<id>/precincts_include:1/`.
- Wayback Machine (`https://web.archive.org/web/<timestamp>id_/<url>`):
  - 20041207193526 and 20181111184314 – http://www.sec.state.ma.us/ele/eleenr/enridx.htm (statewide enrollment 1948–2018)
  - 20150620135250 – http://www.sec.state.ma.us/ele/eleenrollmentstats/enrollmentstats.htm
  - 20150620135717 – http://www.sec.state.ma.us/ele/eleinactivevoters/inactivevotersidx.htm
  - 20101106005522 – http://www.sec.state.ma.us:80/ele/ele04/ele04idx.htm
  - 20071105031600 – http://www.sec.state.ma.us:80/ele/ele00/ele00idx.htm
  - 20041119210820 – http://www.sec.state.ma.us:80/ele/ele02/ele02idx.htm
  - 2005 captures – http://www.sec.state.ma.us/ele/elepdf/poldesstat.pdf and stpoldes.pdf (2004 political-designation reports, scanned)
  - 20101226041255 – http://www.sec.state.ma.us/ele/ele10/enrollment_count_desig_regdt_10132010.pdf
  - 20121107193658 – http://www.sec.state.ma.us/ele/ele12/06NOV2012_ST_Designations_Enrollment_Stats_3.pdf
  - 20120822184331 – http://www.sec.state.ma.us/ele/elepdf/2012_PP_Political_Designation_Enrollment.pdf
  The five political-designation PDFs (2004 PP/SE, 2010 SE, 2012 PP/SE; town × ~20
  designations) are kept raw only and are not parsed.

## Task-specific findings

**ElectionStats (task 3).** No registered-voter or ballots-cast-for-election column exists
in views or CSVs. Each contest CSV has per-precinct `Total Votes Cast` for that office
(= candidates + all others + no preference + blanks); the view page embeds JSON metadata
(`date, party_primary, is_special, n_total_votes, n_blank_votes, …`). For 35 of 46 compared
election/office pairs the statewide sum of `Total Votes Cast` for the top office equals the
official total ballots in Voter-Turnout-Statistics.xlsx exactly; the other 11 differ (listed
in `validation_checks`, check `electionstats_office_total_vs_turnout_statistics_xlsx`).
2000 contests are town-level only (no ward/precinct). Five 2000 primary contests carry
date 2000-11-07 in ElectionStats; the script assigns the calendar dates (2000-03-07 PP,
2000-09-19 SP) and logs this. No 2020 Republican US Senate primary contest was returned by
the search, so 2020 SP office totals cover Dem/Lib/Green-Rainbow only.

**Precinct-level registration (task 4).** Official, public: the Statistics Hub
"by Precinct" sheets (party enrollment by ward/precinct, 2012 SE – 2026 SE). Acquired as
`enrollment_precinct`. The statewide voter file is available only by application to the
Elections Division (restricted users: candidates, parties, committees, researchers, etc.);
it was not requested or obtained.

## Validation (all in validation_checks)

- Town rows sum exactly to every printed county total and statewide total for all 34 PDFs
  (172 + 172 checks, all columns) and 351 towns per file.
- For 2006–2025 town reports, `registered_total − listed parties` summed by county equals the
  county-level "political designations" column exactly (30 files) — i.e. town residuals are the
  unpublished town-level designation counts.
- Hub municipal rows equal PDF town rows (80 file × column checks, 0 mismatches); hub precincts
  sum to municipal (22 files, 0 mismatches).
- PDF statewide totals equal the Wayback statewide history table for all 22 overlapping dates.
- turnout_town: towns sum exactly to each workbook's printed statewide row (60 checks) and
  method columns sum to ballots cast (12 files). Versus Voter-Turnout-Statistics.xlsx: 21/22 match;
  2020 PP town ballots sum is 874 different (ElectionStats 2020 PP sum shows the same 874 gap).
- turnout_town_party: party ballots sum to town totals for 4 of 5 primaries; the 2024 SP workbook
  has no Libertarian sheet although a Libertarian primary was held (307 towns differ, max 251).
- ElectionStats: precinct sums equal `n_total_votes` for 99 of 103 contests (4 differ by 1–6 votes).

## Parsing issues and inconsistencies

- **sec.state.ma.us bot protection (Imperva/Incapsula)**: a session returning its cookies is
  blocked (HTTP 403) from the second request; the script clears cookies before every SOC request
  (stateless requests succeed). Early 403 failures remain in the manifest as FAILED rows.
- **2004 PDFs are scanned images.** OCR at 300 dpi; unreadable glyphs repaired using the
  printed percentage of each cell (6 cells per file, `ocr_repaired_cells`). OCR misread the
  page-1 Franklin county 2004 SE total as 48,664; replaced by the county page's "County Totals"
  value 48,661 (= sum of towns). County assignment for OCR rows uses the crosswalk (an OCR'd page
  header "SUFFOLK Count" had broken page-based county context).
- "NORTH ATTLEBOROUGH" is truncated to "NORTH ATTLEBOROUG" in the PDFs 2004–2025; alias added
  to `ALIASES` in `scripts/common.py`.
- 2015-02-01 PDF: Nantucket county aggregate row has a blank United Independent cell; values
  assigned by x-position (logged).
- Dot leaders in 2008+ PDFs overlap the total-voters digits; '.' characters are dropped before
  word extraction.
- 2006 reports print percentages that are inconsistent with counts for some towns (counts used).
- Town-level political designations are not published 2006–2025 (county/state only); kept as
  the derived `harm_other`. Party columns vary by report (only parties with official status at the
  time are listed); "other" in hub workbooks = all non-listed parties and designations
  (in 2012 hub files it includes Green-Rainbow).
- 2024 PP PDF is named `enrollment_count_20240305.pdf` but prints as-of 2024-02-24 (as_of_date
  uses the printed date); similarly other files named for the election date.
- **2026 State Primary turnout workbook**: municipal Mail and Early columns are identical, town by
  town, to the 2024 State Primary workbook (statewide 520,056 / 28,908), while registered, total
  and election-day columns differ. Flagged in `quality_flag`; method breakdown for that election
  is unreliable as published. Ballots cast and registered voters are unaffected.
- Turnout workbooks change layout every cycle; column positions are specified per file in
  `TURNOUT_SPECS`.
- Statewide enrollment total vs registered voters in Voter-Turnout-Statistics.xlsx for the same
  election: equal for 19 of 27 matched elections (all from 2012 PP onward except 2012 SE, −100).
  Differences 2004–2012: 2004 PP +551, 2004 SE +3,916, 2006 SP +33,279, 2008 PP −297,915,
  2008 SE +166, 2010 SP +8,506, 2010 SE +53, 2012 SE −100 (enrollment minus turnout table).
  Not reconciled; both kept as published.
