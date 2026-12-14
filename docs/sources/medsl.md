# MIT Election Data and Science Lab (MEDSL) — Massachusetts subsets

Script: `scripts/fetch_medsl.py` (idempotent; `uv run python scripts/fetch_medsl.py`).
Retrieved 2026-12-10. All downloads are logged (URL, bytes, SHA-256) in `data/raw/_manifest.csv`.
Dataverse dataset metadata (title, version, release time, license, file ids) captured at run
time in `data/raw/medsl/dataverse_dataset_metadata.json`; pinned GitHub commits in
`data/raw/medsl/github_commits.json`. License of all MEDSL Dataverse datasets: CC0 1.0.

## Access restriction (important)

Several MEDSL Dataverse files are behind a Dataverse **guestbook** (the API returns
`400 "You may not download this file without the required Guestbook response for guestbookID 458"`).
Submitting a guestbook means filling in a form with personal details, which this pipeline does
not do. Affected files and what was used instead:

| Dataset (DOI, version) | Gated file(s) | Fallback used |
|---|---|---|
| County Presidential Election Returns 2000-2024 (10.7910/DVN/VOQCHQ, V20) | `countypres_2000-2024.csv` (id 13573089) | MEDSL GitHub `county-returns` @ `f44e3fc…` `countypres_2000-2016.csv` — older release, **2000-2016 only** |
| Precinct-Level Returns 2018 by Individual State (10.7910/DVN/NVQYMG, V1.1) | `2018-ma-precinct-general.csv` | GitHub `MEDSL/2018-elections-official` @ `42055b1…` `individual_states/2018-ma-precinct-general.zip` (same file name; zip dated 2022-03-07) |
| Precinct-Level Returns 2020 by Individual State (10.7910/DVN/NT66Z3, V8.0, 2026-03-02) | `2020-ma-precinct-general.csv` (id 6100429) | GitHub `MEDSL/2020-elections-official` @ `ad22f37…` (last commit before the state files were moved to Dataverse, 2022-03-14). Dataverse V8.0 may contain later corrections not in this copy. |
| U.S. Senate Precinct-Level Returns 2016 (10.7910/DVN/NLTQAD) | csv + rda | GitHub `MEDSL/official-precinct-returns` @ `5965d5e…` zip (contains no MA rows anyway — no MA Senate race in 2016) |

To obtain the gated current versions, a user can complete the guestbook on the dataset page
(e.g. https://doi.org/10.7910/DVN/VOQCHQ) and drop the file into the matching raw folder.
Missing as a result: **county-level presidential returns for 2020 and 2024** (state-level and
precinct-level returns for those years are present).

## Raw files (`data/raw/medsl/`)

| Folder / file | Source URL | Notes |
|---|---|---|
| `president_1976_2024/1976-2024-president.csv` (+ codebook, sources) | `https://dataverse.harvard.edu/api/access/datafile/13887042?format=original` (DOI 10.7910/DVN/42MVDX, V10.1) | national, 0.5 MB, kept |
| `senate_1976_2024/1976-2024-senate-state.csv` (+ codebook, sources) | `.../datafile/13887039` (DOI 10.7910/DVN/PEJ5QU, V8.0) | national, kept |
| `countypres_2000_2016_github/countypres_2000-2016.csv` | `https://raw.githubusercontent.com/MEDSL/county-returns/f44e3fc105ab3a229b810d769349436bff9bd580/countypres_2000-2016.csv` | fallback, see above |
| `precinct_2016/2016-precinct-{president,senate,state}.zip` | `https://raw.githubusercontent.com/MEDSL/official-precinct-returns/5965d5e572dfb9affaf8b295e6ddee94773a6cf8/2016-precinct-*/…zip` | national zips (13, 6.5, 82 MB) kept; DOIs LYWX3D, NLTQAD, GSZG1O |
| `precinct_2016/2016-precinct-house_MA.csv` | `.../datafile/6412765?format=original` (DOI 10.7910/DVN/PSKDUJ, V12.0) | national file 254 MB **not kept**; MA extract + `…_MA.source.json` with original SHA-256 `2b479b29…81fa4f` |
| `precinct_2016/2016-precinct-all-offices_MA.csv` | derived | MA rows of the four 2016 files stacked (written by the script) |
| `precinct_2018/2018-ma-precinct-general.zip` | GitHub (see table above) | |
| `precinct_2020/2020-ma-precinct-general.zip` | GitHub (see table above) | codebook from commit `a450bb4…` |
| `precinct_2022/ma22_cleaned.csv` | `.../datafile/10855170?format=original` (DOI 10.7910/DVN/UYQIEP, V5.0, 2026-09-18) | |
| `precinct_2024/2024-ma-precinct-general.csv` | `.../datafile/13731133?format=original` (DOI 10.7910/DVN/NYTPDU, V1.0, 2026-05-01) | |
| `primary_precinct_2016_2018/MA_precinct_primary.csv.zip` (+ README) | `https://raw.githubusercontent.com/MEDSL/primary-precinct-returns/ad791b6359cfbabd9ee15f2c2e5e96fb47653aa2/MA/MA_precinct_primary.csv.zip` | no Dataverse deposit exists |

## Processed files (`data/processed/medsl/`)

### `ma_president_state_1976_2024` — 96 rows; `ma_senate_state_1976_2024` — 78 rows
MA rows of the MEDSL statewide files, original columns unchanged (`year, state, state_po,
state_fips, state_cen, state_ic, office, candidate, party_detailed, writein, candidatevotes,
totalvotes, version, notes, party_simplified`; Senate: `year, state, state_po, state_fips,
state_cen, state_ic, office, district, stage, special, candidate, party_detailed, writein, mode,
candidatevotes, totalvotes, unofficial, version, party_simplified`). The MEDSL Senate file covers
November general elections only: the off-cycle MA specials of 2010-01-19 (Brown) and 2013-06-25
(Markey) are **not** in it (the 2010 special is in OpenElections). State-level only, so no town_id.

### `ma_county_president_2000_2016` — 224 rows
MA rows of GitHub `countypres_2000-2016.csv` (14 counties x 5 elections x candidates):
`year, state, state_po, county, FIPS, office, candidate, party, candidatevotes, totalvotes,
version`. Counties are not municipalities, so no town_id. 2020/2024 missing (guestbook).

### `ma_precinct_general_2016_2024` — 414,728 rows (CSV + Parquet)
Stacked MA precinct returns, all offices on the ballot (federal, statewide, Governor's Council,
state legislature, county/local offices, ballot questions where MEDSL included them).

| column | description |
|---|---|
| `year` | 2016, 2018, 2020, 2022, 2024 |
| `stage`, `special`, `date` | MEDSL fields (`date` absent for 2016) |
| `office`, `district` | as MEDSL (office labels differ by year, e.g. `GOVERNOR'S COUNCIL` vs `GOVERNORS COUNCIL`, `SECRETARY OF THE COMMONWEALTH` (2018) vs `SECRETARY OF STATE` (2022)) |
| `county_name`, `county_fips` | county |
| `jurisdiction`, `jurisdiction_fips` | MEDSL jurisdiction (= town for 2016-2022; **= county for 2024**) |
| `town_name_src` | name used for matching: `jurisdiction` (2016-2022) or the town prefix of the 2024 precinct label `TOWN_wardX_precinctY` |
| `town_id`, `cousub_geoid` | canonical keys (all rows matched, 0 unmatched) |
| `precinct` | MEDSL precinct label; 2016-2020 labels (`1`, `1-A`, `W1P2`-style) are unique only **within town**; 2022/2024 labels include the town |
| `candidate`, `party_detailed`, `party_simplified`, `writein` | as MEDSL (2016: `party_detailed` = MEDSL `party`, lower case) |
| `mode` | all `TOTAL` (MA reports no vote-mode split) |
| `votes` | integer |
| `magnitude`, `dataverse`, `readme_check` | MEDSL fields (2018+) |
| `source_file` | raw file the row came from |

Rows / towns by year: 2016 51,882 / 351; 2018 93,946 / 351; 2020 67,982 / 351;
2022 112,721 / 351; 2024 88,197 / 351. Statewide presidential totals (2016, 2020, 2024) for the
winning candidate match the MEDSL state-level file exactly.

### `ma_precinct_primary_2016_2018` — 503,200 rows
MEDSL MA primary precinct file (all columns as source; `votes_` dropped when empty) plus
`town_name_src` (= `jurisdiction_name`), `town_id`, `cousub_geoid`. Elections: 2016-02-02
(State House special primary), 2016-03-01 presidential primary, 2016-09-08 state primary,
2018-09-04 state primary. Precinct labels are `TOWN - WARD X - PCT Y`. All towns matched.

## Coverage gaps / inconsistencies
- No MEDSL MA precinct **primary** data for 2020, 2022 or 2024 exist (the
  `2020-Primaries-Official` repo has no MA folder; no Dataverse primary deposits).
- 2026: `MEDSL/2026-elections-official` contains only 7 states (no MA) as of 2026-12-10.
- `jurisdiction_fips` in the 2018/2020 files uses pre-2020 county-subdivision codes for 6 towns
  that changed Census FIPS (Amherst, Greenfield, North Attleborough, Framingham, Randolph,
  Bridgewater); `cousub_geoid` (current) differs from `jurisdiction_fips` for those 8,524 rows.
  Matching was done by name, not FIPS.
- 2024 `jurisdiction_name`/`jurisdiction_fips` hold county values for MA (likely a MEDSL coding
  choice); naive matching on it would assign rows to the eight towns that share a county name.
- 2016 files carry non-UTF-8 bytes in other states; read with replacement (MA rows unaffected).
- MEDSL warns that fictitious zero-vote rows may exist and that `mode` must be handled to avoid
  double counting (not an issue for MA: single `TOTAL` mode).
- Rows for `BLANKS`/`ALL OTHERS`-type pseudo-candidates are retained as in source.
