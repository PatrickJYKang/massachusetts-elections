# US Census Bureau data (ACS, Decennial Census, CVAP, PEP)

Script: `scripts/fetch_census.py` (run `uv run python scripts/fetch_census.py` from the repo root;
idempotent — existing raw files are re-used, processed tables are rebuilt).
Raw files: `data/raw/census/…`; processed: `data/processed/census/…` (every table as `.csv` + `.parquet`).
All downloads are logged in `data/raw/_manifest.csv` (source `census`) with URL, path, bytes, SHA-256.
Access date for everything: 2026-12-10. Citations: `docs/sources/census_citations.json`.

Scope is data acquisition and preparation only (no analysis). Added dependency: `access-parser`
(pure-Python reader for the 2010 SF1 Access shell that defines the segment layout).

## 1. Access: the Census Data API now needs a key

`api.census.gov` **data** requests without a key return `HTTP 302 → /data/missing_key.html`
(header `x-datawebapi-keyerror: 1`); this happened for every vintage tested (2009–2024) on the first
call, i.e. it is not a rate limit. No `CENSUS_API_KEY` was available, and requesting one means
creating a key/account, which was not done. Consequences:

* All **data** come from the official bulk summary files on `www2.census.gov` (same numbers as the
  API, which is fed from the same products).
* The API is still used — keylessly — for **metadata** only (`…/variables.json`, `…/groups.json`,
  `…/groups/<TABLE>.json`), which supplies labels, concepts and universes. These JSON responses are
  saved under `data/raw/census/api_metadata/`.
* If a key becomes available, nothing needs to change; the bulk-file route is complete.

## 2. Coverage

Geography key: `town_id` (MassGIS 1–351) + `cousub_geoid` (current 10-digit county-subdivision GEOID
from `data/reference/ma_municipalities.csv`). Source codes are kept as `cousub_geoid_source` in the
long tables.

| Product | Vintages | Geographies | Source files |
|---|---|---|---|
| ACS 5-year detailed tables | 2009 (2005-09) … 2024 (2020-24), all 16 | county subdivision (all vintages); block group (2024 only) | 2009–2020: sequence-based state files `…/summary_file/<Y>/data/5_year_seq_by_state/Massachusetts/All_Geographies_Not_Tracts_Block_Groups/` (+ `g<Y>5ma.csv/.txt` geography, `…Seq_Table_Number_Lookup.txt`); 2021–2024: table-based national files `…/summary_file/<Y>/table-based-SF/data/5YRData/acsdt5y<Y>-<table>.dat` |
| CVAP special tabulation (ACS 5-yr) | 2009, 2013–2024 (MCD); 2024 (block group) | MCD = county subdivision; block group | `…/programs-surveys/decennial/rdo/datasets/<Y>/<Y>-cvap/CVAP_<Y-4>-<Y>_ACS_csv_files.zip` |
| Census 2000 SF1 | 2000 | county subdivision | `…/census_2000/datasets/Summary_File_1/Massachusetts/ma000{01,02,04,37}_uf1.zip`, `mageo_uf1.zip` |
| Census 2000 SF3 | 2000 (income = 1999) | county subdivision | `…/census_2000/datasets/Summary_File_3/Massachusetts/ma000{01..07,56,60}_uf3.zip`, `mageo_uf3.zip` |
| 2010 Census SF1 | 2010 | county subdivision | `…/census_2010/04-Summary_File_1/Massachusetts/ma2010.sf1.zip` (+ `SF1_Access2003.mdb` for the segment layout) |
| 2020 Census PL 94-171 | 2020 | county subdivision, block group, block | `…/decennial/2020/data/01-Redistricting_File--PL_94-171/Massachusetts/ma2020.pl.zip` |
| 2020 Census DHC | 2020 | county subdivision | `…/decennial/2020/data/demographic-and-housing-characteristics-file/Massachusetts/ma2020.dhc.zip` (+ `2020-dhc-table-matrix.xlsx`) |
| PEP sub-county totals | 2000–2025 (annual, July 1) | MCD = county subdivision | `…/popest/datasets/2000-2010/intercensal/cities/sub-est00int.csv`, `…/2010-2020/cities/SUB-EST2020_25.csv`, `…/2020-2025/cities/totals/sub-est2025_25.csv` |
| Gazetteer 2010 (land area) | 2010 | county subdivision | re-used `data/raw/boundaries/census_gazetteer/2010_Gaz_cousubs_national.zip` |

(`…` = `https://www2.census.gov`.) The ACS 2021–2025 5-year (vintage 2025) was not on the server
on 2026-12-10, so 2024 is the latest ACS vintage.

Decennial endpoints and county subdivisions: the API metadata for `2000/dec/sf1`, `2000/dec/sf3`,
`2010/dec/sf1`, `2020/dec/pl`, `2020/dec/dhc` all exist; the bulk files all contain summary level 060
(county subdivision), so no alternative geography was needed.

### ACS tables fetched (estimates **and** MOEs)

B01001 sex by age, B01002 median age, B01003 total population, B03002 Hispanic origin by race,
B05001 nativity/citizenship, B05002 place of birth by nativity/citizenship, B05003 sex by age by
nativity/citizenship, B08301 means of transportation (incl. work from home), B15002 and B15003
educational attainment 25+, B17001 poverty, B19013 median household income, B19301 per-capita income,
B23025 employment status (B23001 used instead for 2009–2010), B25001 housing units, B25003 tenure,
B25077 median home value, B29001 citizen voting-age population, C24010 occupation, C24030 industry.

### Raw-file disk policy

The 2021–2024 ACS table-based files and the CVAP zips are **national** (≈20–230 MB per ACS table,
33–56 MB per CVAP zip; ≈5 GB in total). The disk had ~13–17 GB free, so the script downloads each
national file with `download()` (URL + SHA-256 of the full file go to the manifest), writes a
Massachusetts-only extract next to it (`*.MA.dat`, `MCD.MA.csv`, `BlockGr.MA.csv`; only rows whose
GEOID is `0400000US25`, `0600000US25…`, `1500000US25…` are kept, header unchanged) and deletes the
national file. Re-running skips files whose MA extract exists. Everything else (state-level
sequence zips, decennial zips, PEP CSVs) is kept unmodified.

## 3. Processed files (`data/processed/census/`)

| File | Rows × cols | Key | Content |
|---|---|---|---|
| `acs5_municipal` | 5,616 × 268 (351 towns × 16 vintages) | town_id, cousub_geoid, vintage | Harmonised ACS columns + `_moe`, shares + `pct_*_moe`, `acs_period`, `pop_density_sqmi_aland2020` |
| `acs5_municipal_long` | 2,398,032 × 11 | town_id, vintage, variable | Every fetched ACS cell: `table`, `variable` (e.g. `B01001_007`), `estimate`, `moe`, `estimate_sentinel`, `moe_sentinel`, `cousub_geoid_source` |
| `acs5_blockgroup_2024` | 5,116 × 233 | bg_geoid (12-digit) | Harmonised ACS 2020-24 columns for block groups (+ county_fips, tract_geoid) |
| `acs5_blockgroup_2024_long` | 1,545,028 × 8 | bg_geoid, variable | Every fetched ACS 2020-24 block-group cell |
| `cvap_municipal` | 4,563 × 39 (351 × 13 vintages) | town_id, vintage | CVAP special tab: `cvap_total`, `cvap_<race/ethnicity>` + `_moe`, `vap_est`, `citizen_est`, `pop_total_est` |
| `cvap_municipal_long` | 59,319 × 15 | town_id, vintage, lnnumber | CVAP special tab as published (13 lines × tot/adu/cit/cvap est+moe) |
| `cvap_blockgroup_2024` | 5,116 × 32 | bg_geoid | CVAP 2020-24 by block group (citizen + CVAP by race; no tot/adu at this level) |
| `decennial_municipal` | 1,053 × 74 (351 × 2000/2010/2020) | town_id, census_year | Population, race/Hispanic, VAP by race, age bands, median age, housing units/occupancy/tenure, group quarters, densities |
| `decennial_municipal_long` | 277,290 × 8 | town_id, census_year, dataset, variable | Every fetched decennial cell (`variable` = `<table>_<cell>`, e.g. `P12_003`) |
| `dec2000_sf3_municipal` | 351 × 101 | town_id | 2000 SF3: nativity/citizenship, education, poverty, income (1999 $), labour force, occupation, industry, commute, tenure, median value — same column names as ACS |
| `dec2000_sf3_municipal_long` | 89,856 × 8 | town_id, variable | Every fetched SF3 cell |
| `dec2020_pl_blockgroup` | 5,116 × 354 | bg_geoid | PL 94-171 derived columns + **all** PL cells (P1–P5, H1), land/water area, internal point |
| `dec2020_pl_block` | 107,278 × 56 | block_geoid (15-digit) | PL derived columns (pop/race/VAP by race/GQ/housing) + bg_geoid, tract, `cousub_geoid`, `town_id` |
| `pep_municipal_long` | 11,583 × 8 | town_id, series, measure, year | PEP estimates (July 1) and April 1 census/base values, three series |
| `pep_municipal_annual` | 351 × 29 | town_id | `pop_2000` … `pop_2025` (preferred series, see §5) |
| `census_variable_dictionary` | 435 rows | product, column | Column → description, universe, tables, vintages, exact source cells per vintage, MOE column |
| `census_variable_labels` | 7,860 rows | product, vintage, variable | Census label / concept / universe for every raw cell used (from API metadata) |
| `census_qa` | 40 rows | product, vintage | Town-count, recode, sentinel and null checks |

### Column conventions

* Counts are named `pop_*`, `vap_*`, `edu_*`, `lf_*`, `occ_*`, `ind_*`, `commute_*`, `hu_*`, `gq_*`;
  shares are `pct_*` on a 0–100 scale (plus `unemployment_rate`, `lf_participation_rate`,
  `cvap_share_of_pop`). The exact cells summed for each column, per product and vintage, are in
  `census_variable_dictionary.csv` (`source_cells_by_vintage`, e.g.
  `[2009-2024] B01001_007+B01001_008+…`).
* ACS: every derived count has `<col>_moe`. Aggregated MOEs are root-sum-of-squares of the cell MOEs
  (Census-recommended approximation; overstates/understates for many-cell sums). `pct_*_moe` uses
  the Census proportion formula, falling back to the ratio formula when the radicand is negative.
  Medians carry the published MOE.
* Derivations are label-driven (from API metadata of that vintage), not hard-coded line numbers, so
  table re-numbering across vintages is handled; the dictionary records which cells were used.
* Long tables keep every fetched cell: ACS `estimate`, `moe` (sentinels → NaN) and
  `estimate_sentinel`, `moe_sentinel` (the original negative code); decennial `value`.

## 4. Quality checks / missing observations

* **Town counts**: after dropping the 6 "County subdivisions not defined" units, **every** product
  and vintage resolves to exactly **351** towns with no duplicates and no unmatched source rows
  (ACS 2009–2024, CVAP 2009 + 2013–2024, 2000 SF1/SF3, 2010 SF1, 2020 PL/DHC, PEP; see
  `census_qa.csv`). Source rows matched by county + name rather than by GEOID (code changes):
  ACS 2009: 16, 2010–2017: 6, 2018: 5, 2019: 3, 2020–2023: 0, 2024: 4; 2000: 17; 2010: 6; PEP 6/3/4.
* **Totals check**: town sums equal the published state totals (2000: 6,349,097; 2010: 6,547,629;
  2020: 7,029,917); 2020 block and block-group PL totals also sum to 7,029,917; town sums of 2020
  block populations equal the town PL totals exactly.
* **ACS sentinel values** (table-based files 2021–2024; MA towns only, all vintages pooled):
  estimates −666666666 ×6 (median not computable), MOEs −555555555 ×32 (controlled estimate, no
  sampling error), −333333333 ×13 (median in open-ended interval), −222222222 ×6 (no MOE, too few
  cases). All set to NaN in `estimate`/`moe` with the code kept in `*_sentinel`. Sequence-based files
  (2009–2020) carry no codes; suppressed cells are blank → NaN.
* **Missing ACS estimates in towns** (excluding B29001): 9 cells — median household income
  (B19013) for Gosnold/Monroe in some vintages and one B25077 median value. Block groups 2024:
  1,119 sentinel estimates / 1,360 sentinel MOEs; NaN medians: household income 481, home value 449,
  per-capita income 44, median age 43 of 5,116 block groups.
* **B29001 (ACS CVAP) is not published for county subdivisions**: present as blank cells in the
  2018–2020 sequence files and absent from the 2021–2024 cousub rows, so `acs5_municipal` has no
  `cvap_total`; use `cvap_b05003` (all vintages; matches the CVAP special tab within ~0.01%) or
  `cvap_municipal`. B29001 is available for block groups (`acs5_blockgroup_2024.cvap_total`).
* **Block-group ACS tables not published**: B05001, B05002, B05003, B17001 (nativity, citizenship,
  poverty) have no block-group rows, so those columns are absent from `acs5_blockgroup_2024`.
* 76 zero-population 2020 blocks fall in the 00000 water units (`town_id` null).

## 5. Inconsistencies and comparability notes

* **Geography codes changed over time.** Several towns have different county-subdivision FIPS codes
  in older/newer products than in the 2020-based crosswalk: 2000 SF1/SF3 and ACS 2009 use pre-2010
  codes for the "Town city" municipalities (e.g. Barnstable 2500103600 → 2500103690); ACS/CVAP
  2009–2019 use North Attleborough 2500546575 (→ 2500546598); 2024 vintages (ACS 2024, CVAP 2024,
  PEP V2025) use new codes for Amesbury, etc. All were matched by county + normalised name
  (`match_method = county+name`); the source code is kept in `cousub_geoid_source`. Every vintage of
  every product resolves to exactly 351 towns (see §4).
* **"County subdivisions not defined" (COUSUBFP 00000)**: 6 water-only units (in Barnstable 25001, Bristol 25005,
  Essex 25009, Nantucket 25019, Plymouth 25023 and Suffolk 25025 counties — coastal water not assigned to a town)
  appear in every product with population 0; they are dropped from municipal tables (counted in
  `census_qa.n_not_defined_00000`). 76 2020 blocks with zero population lie in these units
  (`town_id` null in `dec2020_pl_block`).
* **ACS 5-year periods overlap** (2005-09, 2006-10, …): consecutive vintages share 4/5 of their
  sample, so year-to-year differences are not independent; compare non-overlapping periods
  (e.g. 2009 vs 2014 vs 2019 vs 2024). `acs_period` labels the period. Dollar amounts
  (`med_hh_income`, `per_capita_income`, `med_home_value`) are nominal in the final year's dollars
  and are **not** inflation-adjusted across vintages. ACS geographies follow the boundaries of the
  final year.
* **Small-town MOEs**: many of MA's small towns (Gosnold, Monroe, Mount Washington, New Ashford,
  Aquinnah, …) have ACS MOEs comparable to or larger than the estimate; shares for such towns are
  extremely noisy (some `pct_*_moe` exceed 100 points). Use the `_moe` columns.
* **Table changes across ACS vintages**: B15003 (detailed education) starts 2012 — `edu_*` columns
  are built from B15002 for **all** vintages for a consistent series (B15003 is in the long table
  from 2012). B23025 starts 2011; 2009–2010 labour-force columns are summed from B23001
  (sex × age × employment; more cells → larger approximate MOEs). B29001 (CVAP) exists in the ACS
  detailed tables only from 2018 and never for county subdivisions (see §4); `cvap_b05003` (citizens
  18+ from B05003: native + naturalized, 18+) is available for all vintages, and the CVAP special
  tabulation (`cvap_municipal`) covers 2009 and 2013–2024. B05002 changed from 15 to 27 cells in 2015
  (derived columns use B05001, unchanged). C24010 uses the 2000 SOC in 2009 (75 cells; groups
  "management, professional, and related", "farming, fishing, and forestry", "construction,
  extraction, and maintenance") and the 2010 SOC from 2010 (73 cells; "management, business,
  science, and arts", "natural resources, construction, and maintenance"): `occ_*` columns not
  applicable to a vintage are NaN. B08301 "worked at home" became "worked from home" and transit
  sub-modes were relabelled (2019+); derived columns are unaffected. Median value / income
  top-codes ("2,000,000+", "250,000+") appear as the top-coded number in the summary files.
* **2000 SF3 vs ACS**: SF3 is the long-form sample (~1 in 6 households) for a single point in time,
  income refers to calendar 1999, poverty to 1999 income; ACS is a rolling ~2.5%/yr sample with
  12-month income. SF3 has no published MOEs (none provided here). 2000 occupation (`P50`) uses the
  same 2000-SOC groups as ACS 2009; 2000 industry (`P49`) uses NAICS-based sectors matching C24030.
  SF3 `H85` (median value, all owner-occupied units) is used for `med_home_value`, matching ACS
  B25077 (SF3 `H76` would be "specified" units only).
* **Decennial**: race uses the Hispanic-by-race tables (2000 P4/P6, 2010 P9/P11, 2020 PL P2/P4);
  2000 was the first census with multiple-race reporting so `pop_nh_two_plus` exists for all three
  years, but 2020 race coding changes (expanded write-ins) raised "two or more races"/"some other
  race" markedly. 2020 data are subject to differential privacy (DAS): only total population and
  housing-unit counts are invariant at block level; small-area (block/block-group) characteristics
  are noisy and can be internally inconsistent. 2020 age and tenure come from the DHC (published
  later, also DAS-protected); race/VAP/GQ/housing from PL 94-171. Group-quarters categories differ
  slightly (2000 "correctional institutions" vs 2010/2020 adult + juvenile facilities; 2000
  "college dormitories" vs "college/university student housing").
* **Land area / density**: `pop_density_sqmi_aland2020` uses 2020 land area for every year;
  decennial rows also have `aland_sqmi_census` (2000: SF1 geographic-header AREALAND; 2010:
  2010 Gazetteer ALAND_SQMI; 2020: crosswalk/TIGER 2020) and `pop_density_sqmi_census_area`.
* **PEP**: three estimate series overlap at 2010 and 2020 (`series` column in the long table; also
  April 1 census/base values). `pep_municipal_annual` takes 2000–2009 from the 2000–2010
  intercensal series, 2010–2019 from Vintage 2020, 2020–2025 from Vintage 2025 — the joins at
  2009/2010 and 2019/2020 are series breaks. No 2010–2020 intercensal series is published for MCDs.

## 6. Access failures / restrictions

* Census Data API: data calls require a key (see §1).
* CVAP special tabulation 2006–2010, 2007–2011, 2008–2012: the `MCD.csv` files contain **no
  Massachusetts records** (the 2008–2012 file contains Maryland, FIPS 24, among the "strong MCD"
  states instead), although the accompanying documentation lists MA. The MA extracts for these
  three years are header-only files; these vintages are absent from `cvap_municipal`.
* An attempt to use the undocumented `data.census.gov/api/...` endpoint was not pursued (blocked by
  the session's permission policy); it is not needed.
* No other download failures.
