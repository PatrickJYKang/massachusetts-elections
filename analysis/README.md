# Who chooses Massachusetts Democrats?

[Interactive report](index.html) · [Study design](../docs/ANALYSIS_PLAN.md) · [Municipal panel](municipal_panel.csv) · [Election calendar](../docs/PRIMARY_CALENDAR.csv)

**The strongest evidence is for a shift in the geography of the broader Democratic coalition.** The towns that were already highly educated in 2000 gained weight. The largest industrial cities in our manufacturing group lost weight. At the same time, the typical September primary came much closer to matching where November Democratic votes were cast. Candidate choice remained sensitive to the particular contest.

The study covers all 351 municipalities. Election results extend through November 2026. Surveys have different coverage. Unless otherwise specified, the geography comparisons below average the four regular September state primaries in 2000–2006 and the four in 2020–2026, giving each date equal weight. We report the intervening six cycles, seven spring presidential primaries and two Senate specials separately.

The [Census atlas](atlas/index.html) adds paired maps, a scatterplot and comparisons across shared town lines.
Read [the findings](atlas/README.md) for evidence on Markey’s vote counts, age, turnout and housing.

## 1. What changed geographically?

| Place group | Primary share, early | Primary share, late | Change | November Democratic change | Change in primary minus November gap |
|---|---:|---:|---:|---:|---:|
| Highest college attainment | 22.13% | 27.21% | +5.08 | +2.39 | +2.70 |
| Lowest college attainment | 19.09% | 13.17% | −5.92 | −3.72 | −2.20 |
| Ten industrial cities | 9.39% | 6.26% | −3.13 | −1.60 | −1.53 |
| Boston | 9.65% | 9.37% | −0.28 | +0.60 | −0.88 |
| Boston metro outside the city | 57.06% | 60.07% | +3.00 | +2.93 | +0.08 |
| Other metropolitan areas | 31.44% | 27.99% | −3.45 | −3.45 | ≈0 |

Changes are percentage points, rounded independently. Groups overlap. The Boston metro shift largely followed the broader coalition. Fall River and New Bedford together went from 3.79% to 1.54% of primary ballots. Newton gained primary weight even as its share of November Democratic votes fell. Worcester fell from 4.04% to 1.75% in September, compared with 2.24% to 1.91% in November. See [town results](geography/town_periods.csv), [annual groups](geography/group_elections.csv) and [period means](geography/group_periods.csv).

We fixed the groups before comparing votes. Rank towns by 2000 bachelor’s attainment among residents 25+, population per square mile or manufacturing employment share. Assign a town to the fifth containing its first adult in cumulative population order, keeping towns whole. The upper education group starts at 44.42% BA+ and contains 83 towns. The lower group contains 50. The industrial group includes Attleboro, Chicopee, Fall River, Fitchburg, Haverhill, Lawrence, Leominster, Lowell, Methuen and New Bedford. Each had at least 35,000 residents and fell in the upper manufacturing fifth. Metro groups use 2020 NECTAs, with micropolitan areas separate. [Town crosswalk](towns.csv)

**Population change alone cannot explain the pattern.** The upper education group gained only 0.29 points of resident population and lost 0.74 points of all general ballots. Its Republican primary share fell 6.20 points, close to its 6.44-point loss in November Republican votes. The ten industrial cities lost just 0.03 points of population share. Changes in a place's weight can coincide with growing absolute counts. In these ten cities, average Democratic primary ballots actually rose from 51,384 to 58,165 as statewide turnout expanded.

**Two ways of measuring education give different answers.** Weight each town’s BA+ percentage by its share of Democratic primary ballots. The average local attainment rate rose from 31.87% in 2000 to 52.29% in 2026, using 2020–24 ACS estimates for the latter. An order-averaged decomposition assigns 5.93 points to shifts in where votes came from and 14.50 to increases in local attainment. These are characteristics of residents, including residents who never voted. The 2000 long form and ACS use different collection methods. [Education decomposition](geography/education_decomposition.csv)

## 2. Participation, timing and stability

We compare a place’s share of primary ballots P, of general Democratic votes G and of all general ballots A. The identity P = A + (G − A) + (P − G) separates overall general participation, geographic concentration of Democratic votes and additional primary representation. A local Democratic two-party percentage answers a different question. The interactive map reports relative weight as 100 × (P/G − 1), while the tables report the absolute gap P − G in points.

**The primary-specific trend is conditional.** For the upper education group, the increase of 2.70 points in P − G becomes 1.57 when pooling counts, 1.84 without the House proxies, 2.34 outside towns with at least 10% of residents in college group quarters, and 2.41 without 2020. Omitting any single endpoint-period election leaves a range of +1.84 to +3.78. The change is +5.42 in presidential-year Septembers and −0.03 in gubernatorial years. It is +0.42 comparing only dates with a competitive statewide Democratic contest, based on two early and three late observations. [Sensitivity checks](geography/changes.csv) · [Weighting](geography/weighting.csv)

The upper group's spring presidential primary share rose only 0.85 points comparing 2000 and 2004 with 2020 and 2024. The spring and September series capture different events. For instance, an incumbent presidential renomination campaign can depress spring participation without determining the state primary field.

**Broader geographic convergence.** For each date, half the sum of absolute town gaps measures the percentage of primary weight that would have to move across towns to reproduce November Democratic geography. This averaged 16.61%, 14.25% and 5.53% in the early, middle and late periods. Distance between the period-average maps also fell, from 11.92% to 4.24%. A shift toward competitive statewide races explains part of the contrast descriptively. The early 2000 and 2004 state primaries averaged just 336,000 ballots and 25.70% distance. Among dates with a competitive statewide Democratic race, the early and late averages were 7.52% and 5.11%. Republican distance also fell, from 17.53% to 7.44%. [Timing](geography/timing.csv) · [Persistence](geography/persistence.csv) · [Alternative general offices](geography/same_office.csv)

Town rankings by primary weight remained stable across the endpoints (Spearman 0.95). The rankings by overrepresentation were much less stable (0.09 for P − G). The 2026 relative-weight pattern clustered geographically (Moran’s I 0.41 using five nearest town centroids, 499 permutations). Within the two densest fifths, a 10-point difference in baseline college attainment went from predicting 6.4 and 4.6 percentage points less relative primary weight to 3.4 and 2.1 more, respectively. In the sparsest fifth the association stayed slightly negative. These are November Democratic vote-weighted bivariate slopes. [Rank comparisons](geography/stability.csv) · [Density](models/density_gradients.csv) · [Spatial checks](models/spatial.csv)

**Inside towns.** On eight September dates from 2012 to 2026, all 351 towns reconciled at precinct level. The statewide geographic distance at precinct resolution was 7.10% in 2026, versus 5.55% at town resolution. Boston’s within-city score was 9.53%. Pair precincts within each cycle only, checking uniqueness and exact municipal sums. Single-row towns sometimes used different labels for their one reporting unit, so both sides are labeled whole. We made no geographic joins across redistricting plans. [Checks](checks/precincts.csv) · [City results](geography/within_cities.csv) · [Precincts](geography/precincts.csv)

### Enrollment and models

Between the 2006 and 2026 state primaries, enrolled Democrats fell from 1,453,689 to 1,252,092 (36.95% to 24.15% of registrants), while unenrolled voters rose from 49.51% to 67.08%. The state [allows unenrolled voters to select a party ballot](https://www.sec.state.ma.us/divisions/elections/voting-information/vote-primary.htm). Dividing Democratic ballots by enrolled Democrats cannot identify members’ turnout. [Registration accounting](geography/registration_accounting.csv)

We model Democratic ballots per 1,000 **all registered voters** on the 17 dates with enrollment (10 state, six presidential and one special in the pooled model). Election effects absorb statewide shocks. Town effects absorb fixed place differences. Regressors include baseline BA+, manufacturing employment and log density interacted with period. Staged controls add contemporaneous BA+, age 65+, income percentile, owner occupancy, Hispanic, non-Hispanic Black and Asian shares, then the fraction of each party’s local House primary ballots in competitive districts. Demographic terms are per ten percentage points or ten income percentiles. Density is per doubling. Compare registration weights with equal town weights.

The adjusted September model estimates that the participation difference associated with ten additional baseline BA points grew by **12.55 ballots per 1,000** in the late period relative to 2006. The equal-town estimate is 9.27, excluding 2020 gives 8.69, and dropping high education margins of error gives 12.60. Only 2006 has early-period state enrollment. The estimate is sensitive to that single baseline. The full state model uses 3,504 observations after six missing income entries. The county-clustered standard error is 2.78, and clustering by date gives 4.10. The three alternative one-way standard errors use cluster-count corrections. With few clusters, one early observation per town and spatial dependence, use the sensitivity estimates ahead of any formal inference. Regressions estimate associations. [Model output](models/participation.csv)

We use the latest completed period ending by the election year from 2000, 2009, 2014, 2019 and 2024. These measure context and can be several years old. The 2026 population comparison uses 2025 estimates. The MOE check excludes ACS education estimates with margins above ten points and retains the 2000 Census baseline. See the [Census notes](../docs/sources/census.md) on series changes.

## 3. Candidate coalitions and Markey

[Candidate results](choices/candidates.csv) · [Town votes](choices/town_votes.csv) · [Pairs](choices/pairs.csv) · [Contest screen](choices/competition_screen.csv)

The main screen captures 27 regular statewide Democratic contests with two candidates at or above 10% of named votes. A 5% cutoff adds the 2024 presidential primary. We analyze two Senate specials separately. Votes for withdrawn candidates remain in the denominator. The screen flags material withdrawals including [Sonia Chang-Díaz](https://www.wbur.org/news/2022/06/23/sonia-chang-diaz-ends-gubernatorial-campaign) and [Quentin Palfrey](https://www.wbur.org/news/2022/08/30/quentin-palfrey-drops-out-attorney-general-race-massachusetts). Minor candidates and House races did not receive a comprehensive campaign-history audit. Competition is a proxy based on realized votes. Incumbency is coded for the screened Democratic contests. We counted blank ballots toward participation but excluded blanks, no preference and pooled write-ins from named vote shares.

* Bradley’s 2000 vote was 46.9% in high-education towns and 28.3% in low-education towns. The corresponding gaps were 21.3 points for Reich in 2002, 16.7 for Patrick in 2006, 14.1 for Berwick in 2014 and about zero for Massie in 2018.
* The 2020 Warren and Sanders maps had opposite correlations with 2000 education (+0.63 and −0.67). The combined share correlated just +0.05. Bradley’s map correlated +0.67 with Obama’s in 2008 and −0.63 with Sanders’s in 2020. Pair comparisons use the geometric mean of the two local named-vote counts. The file also includes equal, fixed adult and Boston-excluded weights.
* Markey went from 57.47% against Lynch in 2013 to 55.43% against Kennedy in 2020 and 64.89% against Moulton in 2026. His 2020–26 improvement was 9.46 points. Multiplying 2026 town shares by 2020 town weights gives 65.31%. The symmetric breakdown assigns −0.04 points to changing town weights and +9.50 to changing local results. The reverse substitution gives 55.78%. Averaging the two possible orders splits their interaction equally. These are shares of votes for the two named candidates.
* Local support rose in 271 towns. The 2020–26 correlation is only 0.11, against 0.69 for 2013–20. Outside towns touching either challenger’s prior House district or Markey’s 2012 district, 254 towns remain. His share there rose 14.18 points and the education correlation still reversed from +0.77 to −0.22. We used actual House election fragments for district exposure, excluding split towns from the clean outside comparison. Candidate identity, incumbency, local loyalties and who voted all vary across these races.

[Decomposition](choices/markey.csv) · [Town contributions](choices/markey_towns.csv) · [District results](choices/districts.csv) · [Markey regressions](models/markey.csv)

[Voteview](choices/legislative_records.csv) places Markey to the left of Lynch on the first dimension in the 112th House. Later challengers served in a different chamber from Markey. The elections do not provide a constant ideological scale. We have not coded a comprehensive series of candidate endorsements or inferred individual ideological change from electoral maps.

## 4. Policy profiles of the towns

The [one- versus two-dimensional test](dimensions/README.md) compares how well a single policy score and separate economic and civil-rights scores predict results in counties excluded from fitting. Open the [interactive comparison](dimensions/index.html) locally to inspect the results by town.

[Codebook with ballot wording](policy/codebook.csv) · [Results](policy/results.csv) · [Question pairs](policy/pairs.csv) · [Candidate comparisons](policy/candidate_links.csv)

All 54 statewide questions are included. The short label describes a yes vote. The focus column states which side is analyzed. On repeal measures the selected side may be no. Use support among yes and no responses, reporting blanks separately. The issue families are descriptive and no single left–right scale is imposed.

* The upper and lower education groups differed by 16.2 points on 2018 gender identity protections and 15.5 on 2022 driver’s license eligibility. The differences were +0.8 on the 2022 surtax, −2.9 on 2024 rideshare unions and +0.2 on the 2024 tipped wage.
* Statewide town maps were often similar. Opposition to income-tax abolition in 2002 and 2008 correlated +0.81. Supporting regulated cannabis sales in 2016 and opposing repeal in 2026 correlated +0.76. Policy design changed across questions.
* Gender identity protections and rideshare unions correlated +0.64 across towns. Comparing residuals after a quadratic adjustment for each year’s Democratic general two-party share gave −0.71, or −0.40 with baseline education and log density added. Different candidates in November, geography and the choice of adjustment can all affect these exploratory comparisons.
* Reweighting the same municipal outcome by P versus G gives an average absolute change of 0.30 points and a maximum of 1.33 across 54 measures. This estimates only the effect of different **town weights**. Whole-electorate ballots do not identify primary voters’ issue positions.

Question models use valid-response weights and the relative P/G gap. Pair weights use geometric means. Candidate links use fixed 2000 adult population weights. Treat the many correlations as exploratory.

## 5. Individual survey evidence

[Full ideology distributions and intervals](survey/ideology.csv) · [Changes](survey/contrasts.csv) · [Repeated issues](survey/repeated_issues.csv) · [Poll tables](survey/umass.csv)

Using Shiro Kuriwaki’s [CES cumulative file, version 12](https://doi.org/10.7910/DVN/II2DB6), we estimate the share choosing liberal or very liberal among self-identified Democrats. We include “not sure” in the denominator, drop missing ideology and zero weights, and normalize the pre-election weights within each group-year. Each even year counts equally. National comparison excludes Massachusetts. Other New England covers the other five states.

| Population | 2006–12 | 2014–18 | 2020–24 |
|---|---:|---:|---:|
| Massachusetts Democrats | 61.1% | 61.5% | 70.0% |
| Other New England Democrats | 52.6% | 55.8% | 70.8% |
| Other U.S. Democrats | 46.3% | 49.4% | 59.7% |
| Other Massachusetts respondents with a party-ID answer | 17.2% | 15.4% | 20.2% |
| MA Democratic identifiers with validated primary participation | 66.5% | 75.0% | 77.6% |

The last row begins in 2008. Validated congressional primary participation does not identify which ballot a respondent chose. The Massachusetts Democratic sample has 1,184, 1,398 and 1,370 respondents, with effective sizes of 597, 745 and 744. The 2025 extension gives 76.4%, but only 92 respondents and an effective size of 56. Keep it separate.

The Massachusetts increase of 8.87 points was 4.55 points smaller than the increase elsewhere in the U.S. The approximate 95% interval for that difference spans −9.83 to +0.73. The difference against the rest of New England was −9.34 points (−16.10 to −2.58). Thus the evidence does not support unusually rapid Massachusetts liberalization. The very liberal share rose from 16.1% to 34.0%. Party identification and primary voting are different populations.

Age-by-degree standardization fixes six cells (under 35, 35–54, 55+, crossed with BA status) to the early Massachusetts Democratic mix. The Massachusetts increase becomes 6.08 points. With leaners included it is 11.02 unadjusted. Including odd years within the stated windows gives 5.75 for identifiers. Standard errors approximate weighted independent observations with year-centered residuals, treating weights and the standardization target as fixed. They omit panel reuse, survey design error and selection into online surveys. The 2010 party-ID measure came from the post-election wave. These are repeated cross sections.

The [CES policy file](https://doi.org/10.7910/DVN/OSXDQO) links on case ID and year. In Massachusetts Democratic samples, support for increased state health spending rose from 62.7% in 2014 to 86.9% in 2020, education spending from 77.1% to 86.3%, and allowing abortion as a matter of choice from 83.4% to 88.3%. Health and education combine the two increase options. Immigration question format and wording varied. The policy file ends in 2021, so the last even year is 2020.

[The 2008 primary exit poll](https://abcnews.com/images/PollingUnit/MADemHorizontal.pdf) and [Edison’s 2020 tables](https://www.washingtonpost.com/elections/election-results/massachusetts-democratic-primary-live-results/) show liberal shares of 59% and 64%, and college graduate shares of 61% and 53%. These are selected snapshots with differing coverage. Additional 2000, 2004 and 2016 [Roper archive](https://ropercenter.cornell.edu/exit-polls/state-primary-exit-polls) microdata were not obtained. No paid or institutional access was used.

In the August UMass polls, with leaners, Markey’s support among liberals and moderates was 66% and 46% in [2020, page 9](https://www.umass.edu/poll/media/287/download#page=9), compared with 71% and 42% in [2026, page 2](https://www.umass.edu/poll/sites/default/files/2026-08/MarkeyMoultonCrosstabsAug2026MassPoll_0.pdf#page=2). The youngest group moved from 71% to 53% and the oldest from 45% to 58%. The 2020 PDF contains two differently weighted tables with the same heading. We used the first, following the Senate-primary sample description. Screens, weights and challengers differ. Subgroup shares are uncertain. None of these surveys tracks individuals from 2000 to 2026.

## Rebuild and audit

From the project root with the processed files and new survey downloads in place, run `uv run python scripts/analyze.py`. Use `uv run python scripts/analyze.py --check` to verify existing tables. [Checks](checks/tests.json) and [hashes](checks/sha256.txt) are written to this directory. Use `uv run python scripts/fetch_study.py` for missing survey inputs and add `--refresh` for a fresh 2026 source comparison. The HTML packs local aggregate data and boundary paths. Its text describes this dated release and should be reviewed after any source updates.

* [2026 refresh](checks/2026_refresh.csv) compared all 56 primary, general and statewide measure municipal files with the state on December 14, 2026. All matched byte for byte. No voting-method analysis uses the suspect primary mail columns.
* [Ballot audit](checks/ballots.csv) compares direct party ballots, office totals and turnout. Count only one office per date. Five dates with published Democratic ballot counts match every town exactly. Sum House district pieces in September 2004 and 2016. November 2004 top-office ballots exceeded the published turnout figure by 3,314. In 2020 we used the direct turnout count, 33 lower than the proxy. The 2008 presidential primary town total exceeds the metadata by two. [FEC results, p. 67](https://www.fec.gov/resources/cms-content/documents/federalelections00.pdf#page=67) independently support September 19, 2000.
* Key inputs and flags are in the [repository guide](../README.md), [source notes](../docs/DATA_GAPS.md), [download log](../data/raw/_manifest.csv) and [contest audit](checks/elections.csv). Each municipal panel row identifies the primary date, election IDs and town. P, G, A, E, R and U are percentages of statewide primary ballots, Democratic general votes, all general ballots, Democratic enrollment, total registration and unenrolled registration respectively. Blank registration fields mean unavailable. All source tables are retained.

