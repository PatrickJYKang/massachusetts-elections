# Outstanding data gaps, access restrictions and known inconsistencies

Status as of 10 December 2026. Per-source details are in `docs/sources/*.md`; failed URLs are in
`docs/FAILED_DOWNLOADS.csv`. Every gap listed here was checked and is a real limit of the source,
not something left unfinished.

## 1. Access restrictions (blocked; left out)

| Item | Restriction | Effect |
|---|---|---|
| Massachusetts statewide voter file (individual records, voting history) | Available only by application to the Secretary of the Commonwealth, for permitted uses | Not requested. Party-switching and individual turnout cannot be observed; only aggregate enrollment and turnout are available. |
| MEDSL county presidential returns 2000–2024 (doi:10.7910/DVN/VOQCHQ) and current Dataverse versions of the 2018/2020 precinct files | Dataverse guestbook form asks for personal details | Not submitted. The GitHub copies were used instead: county presidential data for 2000–2016 only, and a 2020 precinct file from March 2022. PD43+ already gives town-level presidential results for every year, so nothing substantive is lost. |
| Census Data API (data endpoints) | Now requires an API key, which needs an account | The same published estimates were taken from Census bulk files instead. Only labels and metadata came from the keyless API. |
| OMB NECTA delineation spreadsheets (`list3_2020.xls`, `list3.xls` for 2013) | census.gov firewall returns "Request Rejected" | NECTA membership was taken from TIGER NECTA polygons (towns assigned by interior point; NECTAs are made of whole towns). |
| SoS `information-for-voters-2026.htm`, `2026-ballot-questions.htm` | sec.state.ma.us returns HTTP 403 every time | The 2026 voter booklet is left out. 2026 question text and summaries come from PD43+. |
| *Information for Voters* booklets for 2002, 2010, 2012, 2016, 2022, 2024 | No longer on sec.state.ma.us; no usable Internet Archive copy (the 2016 copy is cut off at 1 MiB) | Question wording and summaries are still in PD43+ for every question. Pro/con arguments exist only for 2000, 2004, 2006, 2008, 2014, 2018 and 2020. |

## 2. Coverage gaps in otherwise-collected data

**Election returns (PD43+)**
- 2000 and the 2001 special have **no precinct-level returns**; they are town-level only (39 of 580 elections). Precinct data cover 2002–2026.
- 2000 primary dates are stored as 2000-11-07 in PD43+. They are corrected to 2000-03-07 (presidential) and 2000-09-19 (state primary) and flagged. **The 19 Sep 2000 date should be verified against the printed 2000 PD43.**
- Not collected: state legislature, Governor's Council, county offices, party state committee and minor-party primaries. They are available with the same scripts by adding office IDs.
- U.S. House returns are partial for towns split between districts (see `voteview/ma_town_cd_overlay` for the split shares).

**Ballot questions**
- Local and county questions are included only when they appeared on a **state** election ballot. Town-meeting and municipal-election questions (most Prop 2½ overrides, CPA adoptions, debt exclusions) are not in PD43+ and have no central source.
- Non-binding public-policy questions appear only in the districts that placed them, so coverage is uneven: 539 questions, usually in 1–5 towns each.

**Registration and enrollment**
- **Town-level party enrollment is missing for 2000–2003, 2005, 2007, 2009 and 2011**, and for the 2008 state primary and the 2009–10 specials. No report exists on the live site or in archived index pages. Statewide totals do exist for 2000 and 2002.
- Precinct-level enrollment is available only from October 2012 (Statistics Hub workbooks).
- No source publishes the split between active and inactive voters, so those columns are empty.
- Five Wayback "political designations" PDFs (2004, 2010, 2012) were downloaded but not parsed.

**Turnout**
- Official **town-level turnout tables exist only from the 2016 general onward** (12 elections).
- Before 2016, per-town ballots cast can be approximated from PD43+ "Total Votes Cast" for the top office. For 35 of 46 elections that statewide sum equals official ballots cast exactly (see `registration_turnout.md`).
- The 2026 general is not yet in the SoS statewide turnout workbook.

**Census**
- ACS 5-year: latest available vintage is 2020–2024. The 2021–2025 release is not yet published.
- CVAP special tabulation 2010–2012 has no Massachusetts records at town level (Census file error). Use `cvap_b05003` (citizens 18+, all vintages) instead.
- ACS B29001 (CVAP) is not published for county subdivisions. Block-group ACS lacks nativity, citizenship and poverty.
- Precinct-level demographics have not been built yet. Block and block-group inputs (2020 PL, ACS 2024) are acquired, and the 2022 precinct polygons are in `geography/`.

**Other sources**
- OpenElections (commit 52a4725): no Lt. Governor contests; 2000 is town-level only; missing the 2022 state primary, the 2024 primaries, the 2013 Senate special and all of 2026. The **2012 general file is unreliable** (240 towns, some double-counted). Use only for cross-checks.
- MEDSL: Massachusetts primary precinct data exist only for 2016 and 2018. MEDSL MA files carry ballot questions only for 2020.
- Voteview: the 119th Congress is a snapshot (2026-12-10). District boundaries for the 1992 plan are low-resolution, so town assignments for the 106th–107th Congresses are approximate.

## 3. Known inconsistencies in official sources (documented, not altered)

| Source | Issue |
|---|---|
| PD43+ | 7 elections whose published statewide TOTALS row disagrees with the sum of town rows. The town rows are internally consistent and match other offices on the same ballot. Largest: 2014 Treasurer Dem. primary, where the TOTALS row doesn't add to its own total. |
| PD43+ | 35 elections where precinct sums differ from town rows by 1–6 votes in 2–6 cells (mostly 2006 and 2010). |
| PD43+ | 2000 ballot Question 3 is 223 ballots short of the official total at town level. |
| SoS ballot archive | 2014 Q4 and 2010 Q2 differ from PD43+ by apparent transcription errors (100 and 36 votes). |
| SoS turnout workbooks | 2026 state primary: town mail and early-vote columns are copied from 2024, so they are flagged (`quality_flag`). 2024 state primary: Libertarian sheet missing. |
| SoS enrollment vs. turnout | Registered-voter counts differ for 8 elections in 2004–2012 (e.g. 2008 presidential primary −297,915). Both are kept as published. |
| MEDSL 2018 primary (GitHub copy) | Runs a few hundred votes short of PD43+ in 3–10 towns per contest. PD43+ stays the reference. |

## 4. Cross-source agreement (`docs/CROSS_SOURCE_VALIDATION.csv`)

PD43+ and MEDSL agree **exactly, in all 351 towns**, for the top two candidates of:
- the 2016/2020/2024 presidential generals;
- the 2018/2020/2024 Senate generals;
- the 2018/2022 gubernatorial generals;
- the 2016 Democratic and Republican presidential primaries;
- the 2020 statewide ballot questions.

Census town sums equal the official state totals for 2000 (6,349,097), 2010 (6,547,629) and 2020 (7,029,917).
Enrollment town rows sum exactly to published county and state totals in all 34 reports.

## 5. Suggested next acquisitions (optional)

1. Apply for the statewide voter file if individual-level vote history is needed.
2. Add state legislative primaries from PD43+ (same pipeline), which have far more contested Democratic primaries than statewide offices.
3. Build a precinct-to-block crosswalk (2022 precincts × 2020 blocks) to attach demographics to precincts.
4. Re-run `fetch_census.py` once the 2021–2025 ACS is released.
