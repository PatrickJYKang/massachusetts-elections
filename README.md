# Massachusetts Democratic electorate (2000–2026)

Which communities choose Democratic nominees in Massachusetts, and how has their influence changed?
This study compares 23 primary dates across all 351 municipalities, 54 statewide ballot questions,
and survey evidence on political attitudes.

**[Open the interactive election atlases](https://patrickjykang.github.io/massachusetts-elections/)** · [Census & the vote](https://patrickjykang.github.io/massachusetts-elections/atlas/) · [Primary participation](https://patrickjykang.github.io/massachusetts-elections/study/) · [Where Markey gained](https://patrickjykang.github.io/massachusetts-elections/dimensions/)

**[Read the findings and methods](analysis/README.md)** · [Download the interactive report](https://github.com/PatrickJYKang/massachusetts-elections/raw/refs/heads/main/analysis/index.html) · [Explore the municipal data](analysis/municipal_panel.csv)

Save the HTML report and open it in a browser to explore the maps and charts offline.
See the [analysis plan](docs/ANALYSIS_PLAN.md) and [election calendar](docs/PRIMARY_CALENDAR.csv) for the design.

### How do local demographics line up with voting?

Open [Census & the vote](analysis/atlas/index.html) locally to compare 45 Census characteristics
with 414 election measures on linked maps. The [findings and methods](analysis/atlas/README.md)
cover Markey’s vote counts, primary participation, ballot questions and comparisons between neighbors.
Rebuild the atlas from the aggregate files with `uv run python scripts/census_atlas.py`.

### Do economic and civil-rights votes predict different primary coalitions?

The [follow-up study](analysis/dimensions/README.md) compares one score with two across 27 contests.
Open [the town comparison](analysis/dimensions/index.html) locally, or run
`uv run python scripts/dimensions.py` to rebuild it from the aggregate results.

## Main findings

* The 83 municipalities with the highest college attainment in 2000 supplied 22.1% of Democratic state primary ballots in 2000–2006 and 27.2% in 2020–2026. The ten industrial cities in the study went from 9.4% to 6.3%.
* The primary electorate came closer to matching the geography of the November Democratic vote. The difference narrowed less when comparing only competitive statewide primaries.
* Among Massachusetts Democratic identifiers, the share describing themselves as liberal or very liberal rose from 61% in 2006–2012 to 70% in 2020–2024. Survey respondents and primary participants are distinct populations.

## Reproduce the study

GitHub Pages publishes the three interactive reports when their files change on `main`.
The hosted reports download their data separately so they can show progress. The original HTML files in `analysis/` still work offline.
To preview the hosted version, run these commands and open [the local site](http://127.0.0.1:8000/).

```bash
python3 scripts/build_pages.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory output/pages
```

With [uv](https://docs.astral.sh/uv/) installed, verify the published results from the project root.

```bash
uv sync --locked
uv run python scripts/analyze.py --check
```

The repository includes the processed election, demographic and geographic inputs used in the analysis.
To rebuild the results, first fetch the CES survey files and UMass poll tables. The survey microdata stay local.

```bash
uv run python scripts/fetch_study.py
uv run python scripts/analyze.py
```

## Rebuild the full source collection

* Primary unit: the **351 municipalities** (cities and towns). Precinct-level data are kept wherever the source publishes them.
* Downloads are logged with their SHA-256 checksums in [the source manifest](data/raw/_manifest.csv). Raw files and larger intermediate datasets are excluded from Git.
* The full pipeline builds CSV and Parquet tables, compressed precinct files and GeoJSON boundaries. The layout and inventories below describe the complete local collection.

Run the steps in order. Each step skips files that are already downloaded.

```bash
uv run python scripts/fetch_boundaries.py
```

```bash
uv run python scripts/fetch_electionstats.py && uv run python scripts/process_electionstats.py
```

```bash
uv run python scripts/fetch_ballot_questions.py && uv run python scripts/process_ballot_questions.py
```

```bash
uv run python scripts/fetch_registration_turnout.py
```

```bash
uv run python scripts/fetch_census.py
```

```bash
uv run python scripts/fetch_voteview.py && uv run python scripts/fetch_medsl.py && uv run python scripts/fetch_openelections.py
```

```bash
uv run python scripts/build_inventory.py
```

## Join keys

| Key | Meaning | Where it is defined |
|---|---|---|
| `town_id` | MassGIS TOWN_ID, 1–351 (alphabetical). **Canonical municipal key.** | `data/reference/ma_municipalities.csv` |
| `cousub_geoid` | 10-digit Census county subdivision GEOID (`25` + county + cousub), used for Census/ACS joins | same |
| `county_fips` | 5-digit county FIPS | same |
| `precinct_key` | `town_id|ward|precinct` as published by PD43+ (ward is blank in towns without wards) | election and ballot-question precinct tables |
| `election_id`, `question_id` | PD43+ identifiers | election / ballot-question indexes |
| `icpsr`, `congress`, `district_code` | Voteview member identifiers | `data/processed/voteview/` |

Name matching goes through `scripts/common.py:norm_town()`, which handles "Manchester-by-the-Sea",
"N. Attleborough", "E. Longmeadow" and similar variants. Every source resolves to all 351 towns.

The crosswalk also carries each town's county, land area, centroid, **CBSA / metropolitan division / CSA (2023)**
and **NECTA / NECTA division / combined NECTA (2020, plus 2013 NECTA)**. NECTAs are the town-based metro areas used
in New England; OMB discontinued them after 2020.

## Layout

```
data/
  raw/                       untouched downloads, one folder per source; _manifest.csv logs URL, path, bytes, sha256, time, status
    electionstats/           PD43+ search pages, election pages, municipal and precinct CSVs, ballot_questions/
    sos_ballot_measures/     SoS statewide ballot-measure archive, Information for Voters PDFs
    registration_turnout/    SoS enrollment and turnout reports
    census/                  Census API JSON responses (ACS 5-year, decennial)
    boundaries/              MassGIS towns and precincts, TIGER/Line, Gazetteer, OMB delineations
    voteview/  medsl/  openelections/
  reference/ma_municipalities.csv   351-row crosswalk (the join backbone)
  processed/
    elections/               returns_municipal_long, returns_precinct_long, elections_index, official totals, wide/
    ballot_questions/        index, municipal long/wide, precinct, SoS archive, validation
    registration_turnout/    party enrollment and turnout by town
    census/                  ACS and decennial tables by town (plus block group / block for later precinct work)
    geography/               municipalities and precincts (2012, 2022) GeoJSON
    voteview/  medsl/  openelections/
docs/
  DATA_INVENTORY.csv         every processed file: rows, columns, keys, coverage
  RAW_INVENTORY.csv          raw files and MB per source, failed URLs
  FAILED_DOWNLOADS.csv
  DATA_GAPS.md               outstanding gaps and access restrictions
  sources/*.md               per-source coverage, schema, URLs, missing data, inconsistencies
  sources/*_citations.json   citation metadata (MLA 9)
scripts/                     reproducible acquisition and processing (Python 3.12, uv)
analysis/                    interactive report, models, survey estimates, municipal results and checks
```

## Source priority

For official results, use **PD43+** (`data/processed/elections`, `data/processed/ballot_questions`).
MEDSL and OpenElections are kept for cross-checks and for fields PD43+ does not have.
See `docs/sources/` for the known discrepancies between sources.
