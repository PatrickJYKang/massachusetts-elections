# OpenElections — Massachusetts (`openelections/openelections-data-ma`)

Script: `scripts/fetch_openelections.py` (idempotent; `uv run python scripts/fetch_openelections.py`;
`--sha <commit>` to pull another commit). Retrieved 2026-12-10.

- Repository: https://github.com/openelections/openelections-data-ma
- **Commit pulled: `52a4725aba0f7af3bd6ec1c12a562d480195b7de`** (master HEAD, committed 2026-11-21).
- Method: GitHub tree API (`/repos/openelections/openelections-data-ma/git/trees/<sha>?recursive=1`),
  then each file from `https://raw.githubusercontent.com/openelections/openelections-data-ma/<sha>/<path>`.
  No clone. Tree listing (paths, blob SHAs, sizes) saved in `data/raw/openelections/commit.json`;
  every file logged with SHA-256 in `data/raw/_manifest.csv`; downloaded sizes verified against
  the tree sizes.
- Raw: `data/raw/openelections/52a4725aba0f/<year>/…` — all 43 CSVs (2000-2024; the repo has no
  2026 folder) plus `2022/20221108__validation.md`, `2024/20241105__validation.md`, `README.md`.
- No license file in the repository.

## Processed files (`data/processed/openelections/`)

### `ma_statewide_ushouse_precinct_2000_2024.{parquet,csv}` — 1,951,145 rows
Rows of every included file whose office is President, U.S. Senate, U.S. House, Governor,
Lieutenant Governor, Attorney General, Secretary of the Commonwealth, Treasurer or Auditor.
State-legislative, Governor's Council and county offices are excluded (they remain in raw).

| column | description |
|---|---|
| `year`, `election_date` | from the file name (`YYYYMMDD__ma__…`) |
| `stage` | `primary` / `general` |
| `special` | True only for the 2010-01-19 U.S. Senate special general |
| `presidential_primary` | True for the March presidential-preference primaries |
| `office_std` | harmonised office (labels above) |
| `office`, `district`, `party`, `candidate`, `votes` | verbatim from source (strings) |
| `votes_num` | numeric votes (commas stripped) |
| `county`, `town`, `ward`, `precinct` | verbatim geography (county only in 2012 general) |
| `town_src` | town name used for matching (= `town`; for the 2012 general, parsed from `precinct`) |
| `town_id`, `cousub_geoid` | canonical keys; null only for `geo_level` state/county rows |
| `geo_level` | `precinct` (town + ward + precinct), `town` (no precinct), `county` (2012 county subtotals), `state` (statewide `TOTALS` rows) |
| `candidate_type` | `candidate`, `total_votes_cast`, `blank`, `all_others`, `write_in`, `no_preference` (pseudo-candidate rows kept as in source) |
| `is_precinct_total_row` | precinct label contains "TOTAL" (none in the included files) |
| `file`, `file_geo` | source file and the geography in its name |

A precinct unit is `(town_id, ward, precinct)`; `precinct` alone repeats across towns.
**Do not sum across `geo_level`s or across `candidate_type`s without filtering** — files
contain `Total Votes Cast` rows and statewide `TOTALS` rows alongside candidate rows.

### `coverage_by_year_office.{csv,parquet}`
Rows, distinct towns, distinct precinct labels and vote sum by
`year, election_date, stage, office_std, geo_level`.

### `file_inventory.{csv,parquet}`
Every downloaded CSV: date, stage, special flag, geography in the name, row count, header, and
`included_in_combined`.

## Coverage (offices present in the combined table)

| election | offices | geography |
|---|---|---|
| 2000-03-07 pres. primary | President | **town only** |
| 2000-09-19 primary | U.S. House, U.S. Senate | town only |
| 2000-11-07 general | President, U.S. House, U.S. Senate | town only |
| 2002 primary / general | Gov, AG, Sec, Treas, Aud, U.S. House, U.S. Senate | precinct |
| 2004 pres. primary; primary; general | President; U.S. House; President + U.S. House | precinct |
| 2006 primary / general | Gov, AG, Sec, Treas, Aud, U.S. House, U.S. Senate | precinct |
| 2008 pres. primary; primary; general | President; House + Senate; President + House + Senate | precinct |
| 2010-01-19 special general | U.S. Senate | precinct |
| 2010 primary | Gov, AG, Sec, Treas, Aud, U.S. House | precinct |
| 2010 general | Gov, AG, Sec, Treas, Aud, U.S. House | precinct |
| 2012 pres. primary; primary | President; U.S. House + U.S. Senate | precinct |
| 2012-11-06 general | President, U.S. House, U.S. Senate | **irregular** — see below |
| 2014 primary / general | Gov, AG, Sec, Treas, Aud, U.S. House, U.S. Senate | precinct |
| 2016 pres. primary; primary; general | President; U.S. House; President + U.S. House | precinct |
| 2018 primary / general | Gov, AG, Sec, Treas, Aud, U.S. House, U.S. Senate | precinct |
| 2020 pres. primary; primary; general | President; House + Senate; President + House + Senate | precinct |
| 2022-11-08 general | Gov, AG, Sec, Treas, Aud, U.S. House | precinct |
| 2024-11-05 general | President, U.S. House, U.S. Senate | precinct |

All 351 towns are present in every election except the 2000-09-19 primary and 2006 primary
U.S. House (350) and the 2012 general (240).

## Missing observations
- **Lieutenant Governor**: no file contains a Lt. Governor contest (primaries 2002-2022 not
  transcribed; in generals Governor is a joint Gov/LG ticket labelled `Governor`).
- **Elections absent from the repo**: 2022-09-06 state primary; 2024-03-05 presidential primary;
  2024-09-03 state primary; all 2026 elections; the 2013 U.S. Senate special primary
  (2013-04-30) and general (2013-06-25); special U.S. House elections (e.g. MA-5 2013).
- 2000 files are town-level (no ward/precinct).
- Offices not on the ballot in a year are naturally absent (e.g. no U.S. Senate in 2004, 2016,
  2022, or in November 2010).

## Inconsistencies handled / documented
- **2010 general file contains U.S. Senate rows that are an exact copy of the 2010-01-19 special
  election** (Brown/Coakley/Kennedy; 13,044 rows identical on town, precinct, candidate, votes).
  There was no Senate contest on 2010-11-02, so these rows are dropped from the combined table
  (they remain in the raw file).
- **2012 general** (`2012/20121106__ma__general__precinct.csv`) has a different layout
  (`county,town,precinct,…`; party as `D`/`R`): `town` is blank for ~97 % of rows, so the town is
  parsed as the longest prefix of the precinct label (`Boston W01P04`, `Milford 2`,
  `Great Barrington A`, `Hanover3`) that matches a municipality. Precinct rows cover only 240
  towns; 10 Cape/Islands towns also have duplicate town-level rows; 4,504 county-level subtotal
  rows have no town. U.S. House district 1 is labelled `Congress 1` (mapped to U.S. House).
  Obama's precinct-row total is 1,879,570 vs the certified 1,921,290 (MEDSL state file).
  Treat this election as incomplete.
- **2016 general**: in addition to the statewide precinct file, the repo has 11 town-specific
  precinct files (Acton, Auburn, Barnstable, Belmont, Brookline, Chelmsford, Dedham, Falmouth,
  Freetown, Somerset, Spencer) and a 25-town summary file whose `county` column actually holds
  town names (`20161108__ma__general.csv`). They duplicate towns in the statewide file, use
  different candidate spellings and include `Total` precinct rows; they are downloaded but
  **excluded** from the combined table (`included_in_combined = False`).
- Party labels are not harmonised (`Democratic`, `D`, `Green-Rainbow`/`Green-rainbow`,
  `(Write-In)`, …); kept verbatim.
- One raw file (2016 Barnstable) uses CR-only line endings; pandas reads it correctly.
- Town names use abbreviations (`E. Bridgewater`, `N. Attleborough`); all resolved by
  `common.norm_town` — no additional aliases were needed (0 unmatched names).
- Statewide presidential totals for the winner match the MEDSL state file exactly for 2000,
  2004, 2008, 2016, 2020 and 2024.
