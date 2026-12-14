# Voteview (DW-NOMINATE, roll calls) + congressional-district overlay

Script: `scripts/fetch_voteview.py` (idempotent; `uv run python scripts/fetch_voteview.py`).
Retrieved 2026-12-10. Every download is logged with SHA-256 in `data/raw/_manifest.csv`.

## Sources

| What | URL pattern | Local raw path |
|---|---|---|
| Members + DW-NOMINATE / Nokken-Poole | `https://voteview.com/static/data/out/members/{H,S}{106..119}_members.csv` | `data/raw/voteview/members/` |
| Individual votes | `https://voteview.com/static/data/out/votes/{H,S}{106..119}_votes.csv` | `data/raw/voteview/votes/` |
| Roll-call metadata | `https://voteview.com/static/data/out/rollcalls/{H,S}{106..119}_rollcalls.csv` | `data/raw/voteview/rollcalls/` |
| Party summaries | `https://voteview.com/static/data/out/parties/{H,S}{106..119}_parties.csv` | `data/raw/voteview/parties/` |
| CD boundaries, 1992 plan (106th-107th) | `https://www2.census.gov/geo/tiger/PREVGENZ/cd/cd106shp/cd25_106_shp.zip` | `data/raw/voteview/census_cd/` |
| CD boundaries, 2002 plan (108th-112th) | `https://www2.census.gov/geo/tiger/TIGER2010/CD/108/tl_2010_25_cd108.zip` | same |
| CD boundaries, 2012 plan (113th-117th) | `https://www2.census.gov/geo/tiger/TIGER2013/CD/tl_2013_us_cd113.zip` (national, 39 MB; kept, MA filtered at read) | same |
| CD boundaries, 2022 plan (118th) | `https://www2.census.gov/geo/tiger/TIGER2022/CD/tl_2022_25_cd118.zip` | same |
| CD boundaries, 2022 plan (119th vintage) | `https://www2.census.gov/geo/tiger/TIGER2024/CD/tl_2024_25_cd119.zip` | same |

All 28 per-congress files of each type were downloaded (106th-119th x House/Senate). Largest raw
vote file (H110) is 21.5 MB, so nothing was gzipped (threshold 200 MB). Voteview regenerates these files
daily (server Last-Modified 2026-12-10 07:17 GMT); the 119th Congress (2025-2027) is in progress,
so its votes/rollcalls (latest rollcall date 2026-12-09) and its NOMINATE scores are a snapshot and
will change. Re-running the script will NOT refresh files that already exist; delete them to refresh.

## Processed files (`data/processed/voteview/`)

### `ma_members.csv` / `.parquet` — 168 rows
All member-congress rows with `state_abbrev == "MA"`, House and Senate, congresses 106-119
(19 distinct House members, 7 distinct senators). Columns exactly as Voteview:
`congress, chamber, icpsr, state_icpsr, district_code, state_abbrev, party_code, occupancy,
last_means, bioname, bioguide_id, born, died, nominate_dim1, nominate_dim2,
nominate_log_likelihood, nominate_geo_mean_probability, nominate_number_of_votes,
nominate_number_of_errors, conditional, nokken_poole_dim1, nokken_poole_dim2`.
`nominate_*` = DW-NOMINATE (one score per member over the career, repeated across congresses);
`nokken_poole_*` = congress-specific Nokken-Poole scores. No MA member has missing NOMINATE scores.
`district_code` is 0 for senators. `party_code`: 100 = Democrat, 200 = Republican (see Voteview
party list; `parties_106_119.csv` has names). `occupancy`/`last_means` describe mid-term
replacements (e.g. 113th House has 10 MA rows for 9 seats: Markey -> Clark in MA-5; 111th Senate
has 4 rows: Kennedy, Kirk, Brown, Kerry; 113th Senate 4 rows: Kerry, Cowan, Markey, Warren).

### `ma_member_votes.parquet` — 184,137 rows
Long table `congress, chamber, rollnumber, icpsr, cast_code, prob` for every roll call on which an
MA member (by icpsr from the members file of the same congress/chamber) has a record.
`prob` = NOMINATE-estimated probability of the observed choice; missing (39,061 rows) when the
member did not vote or the roll call is unscaled.

Voteview `cast_code` key:

| code | meaning |
|---|---|
| 0 | Not a member of the chamber when the vote was taken |
| 1 | Yea |
| 2 | Paired Yea |
| 3 | Announced Yea |
| 4 | Announced Nay |
| 5 | Paired Nay |
| 6 | Nay |
| 7 | Present (some congresses) |
| 8 | Present (some congresses) |
| 9 | Not voting (abstention) |

Codes observed for MA members: 1 (109,324), 6 (66,481), 7 (161), 9 (8,171).

### `ma_rollcalls.parquet` — 26,902 rows
All roll calls of both chambers, congresses 106-119 (MA members sit in every chamber-congress, so
this is the full chamber set). Columns as Voteview: `congress, chamber, rollnumber, date, session,
clerk_rollnumber, majority_requirement, yea_count, nay_count, nominate_mid_1, nominate_mid_2,
nominate_spread_1, nominate_spread_2, nominate_log_likelihood, bill_number, vote_result,
vote_desc, vote_question, dtl_desc`. Join to votes on `(congress, chamber, rollnumber)`.

### `parties_106_119.csv` / `.parquet` — 106 rows
Voteview party summaries per congress/chamber (national, not MA-specific): `party_code,
party_name, n_members, nominate_dim{1,2}_{median,mean}`.

### `ma_house_member_districts.csv` / `.parquet` — 136 rows
MA House member -> district per congress: `congress, icpsr, bioname, party_code, district_code,
occupancy, last_means, bioguide_id, district_plan, start_year`. `district_plan` names the
boundary plan in force (`1992` for 106-107, `2002` for 108-112, `2012` for 113-117, `2022` for
118-119) and keys into the overlay below. 10 districts through the 112th, 9 from the 113th.

### `ma_town_cd_overlay.csv` / `.parquet` — 2,064 rows
Municipality x congressional district area overlay, one row per (plan, town, district) piece.
Built by intersecting `data/processed/geography/ma_municipalities.geojson` (MassGIS town
polygons, 351 towns) with the Census CD polygons, in EPSG:26986 (NAD83 / Massachusetts Mainland).

| column | description |
|---|---|
| `plan` | `1992`, `2002`, `2012`, `2022` (TIGER 2022 cd118), `2022_cd119` (TIGER 2024 cd119; same plan, re-vintaged linework) |
| `congresses` | congress range the plan applies to |
| `tiger_file` | source boundary file |
| `town_id`, `town_name`, `cousub_geoid` | canonical municipality keys |
| `district_code` | congressional district number (matches Voteview `district_code`) |
| `area_m2` | area of the town∩district piece (m², EPSG:26986) |
| `town_area_m2` | area of the MassGIS town polygon |
| `share_of_town_area` | `area_m2 / town_area_m2` |
| `town_coverage` | sum of retained shares for the town in that plan (<1 where CD and town linework disagree, mostly along the coast) |
| `share_normalised` | `share_of_town_area / town_coverage` (sums to 1 per town-plan) |
| `small_piece` | piece < 1 % of town area (often linework mismatch rather than a real split) |
| `is_split_town` | town has ≥ 2 pieces each ≥ 1 % of its area |
| `is_primary_district` | piece with the largest share for that town-plan |

All 351 towns appear in every plan. Slivers < 0.1 % of a town's area (678 fragments from
misaligned TIGER vs MassGIS linework) are dropped. Shares are *land-area* shares of the MassGIS
polygon, not population shares. Split towns (≥1 % pieces): 1992 plan 32 (inflated by the coarse
boundary file), 2002 plan 8, 2012 plan 11, 2022 plan 9 (Bedford, Billerica, Boston, Cambridge,
Milton, Raynham, Webster, Wellesley, Westminster).

`ma_congressional_districts.geojson`: the MA district polygons for each plan (EPSG:4326),
columns `district_code, plan, congresses`.

## Caveats / inconsistencies
- **1992 plan geometry is coarse.** Only the Census 2000-era *generalized cartographic* file
  (`cd25_106_shp.zip`, 32 KB) is available for the 106th Congress; it ships without a `.prj`
  and was assumed to be geographic NAD83 (EPSG:4269). Town coverage is as low as 0.74 (Hull)
  and several "splits" are generalization artefacts. Treat 106th-107th town->district
  assignments as approximate; prefer `is_primary_district`.
- The 2012-plan file is the 2013 TIGER national file (no state-level CD113 file exists); the
  2002-plan file is TIGER 2010 `cd108` (the 2002 plan was unchanged through the 112th).
- TIGER CD polygons include coastal water; MassGIS town polygons do not, so `town_coverage` is
  computed against the town polygon, not the district.
- MA had no mid-decade redistricting, so plan assignment by congress is exact.
- Voteview `icpsr` codes are stable across congresses for the same person; party switches would
  create new icpsr codes (none among MA members 1999-2026).
