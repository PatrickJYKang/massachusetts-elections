# Census & the vote in Massachusetts, 2000–2026

[Open the offline atlas](index.html) · [All comparisons](correlations.csv) · [Follow-up tests](followups.csv) · [Rebuild script](../../scripts/census_atlas.py)

The geography of Markey’s primary gains is almost the mirror image of the geography of Democratic presidential gains. The strongest common thread is **where college attainment was already high in 2000**. The change in local college attainment has a much weaker relationship with either result.

The atlas pairs 45 Census characteristics with 414 measures of voting, registration and participation in 351 municipalities. It also compares demographic change with electoral change. This is an exploratory study of places. Census estimates describe residents, general elections include people who skip primaries, and the two Senate primaries had different challengers. No result identifies an individual’s vote or a switch between candidates.

## How large are the differences?

The atlas lets you set the difference between two towns in the selected Census characteristic. It shows the fitted electoral difference in points or ballots per 1,000 registered voters. The controls are listed below each estimate. Here are six comparisons from the [standard models](correlations.csv).

| Higher Census measure | Election outcome | Adjusted difference | Range leaving out one county |
|---|---|---:|---:|
| 10 points more adults with a bachelor’s degree or higher | Democratic presidential share change, 2000–24 | +4.67 points | +4.17 to +4.87 |
| Same 10 points | Markey primary share change, 2020–26 | −6.80 points | −7.04 to −6.63 |
| 5 points more residents aged 65+ | September 2026 Democratic ballots per 1,000 registered | +22.06 | +20.38 to +25.95 |
| 5 points higher poverty | November 2026 turnout | −3.70 points | −4.01 to −2.93 |
| 10 points more renter-occupied households | 2026 Q7 Yes share on smaller lots | +1.81 points | +1.67 to +2.09 |
| 1 point more workers commuting by bicycle | Warren’s 2020 presidential primary share | +1.83 points | +1.51 to +1.91 |

The ranges measure how sensitive the estimates are to geography. They are not confidence intervals. The [expanded models](followups.csv) reduce the age estimate to +18.96 ballots per 1,000 after adding registration, poverty and competition, the renter estimate to +1.54 points after adding per capita income, and the cycling estimate to +1.17 points with additional controls for local context. All differences are descriptive.

## 1. The same college map points in opposite directions

| Town characteristic | Democratic presidential share change, 2000–24 | Markey primary share change, 2020–26 |
|---|---:|---:|
| Bachelor’s or higher in 2000 | +0.80 | −0.85 |
| Bachelor’s or higher in 2020–24 | +0.81 | −0.88 |
| Change in college attainment over the relevant Census windows | +0.28 | −0.02 |
| Recent college attainment, each town weighted equally | +0.77 | −0.83 |
| Recent college attainment, adjusted differences between neighbors | +0.74 | −0.88 |

Entries are correlations. Education is the percentage of adults aged 25 or older with at least a bachelor’s degree. Changes in education compare 2000 with 2020–24 for the presidential column and 2015–19 with 2020–24 for Markey. The latter window ends two years before the second primary. Differences between noisy survey estimates can dilute the change correlations.

**The presidential shift accelerates after 2012.** Hold both education and adult population weights at their 2000 values. The correlation between college attainment and Democratic two-party presidential share was −0.04 in 2000, +0.12 in 2004, +0.16 in 2008, +0.02 in 2012, +0.39 in 2016, +0.51 in 2020 and +0.61 in 2024. On that same fixed map, Markey went from +0.59 against Lynch in 2013 to +0.77 against Kennedy in 2020 and −0.34 against Moulton in 2026. [Common-weight series](trends.csv)

**Registration and participation tell different stories.** Using the same fixed map, the correlation of 2000 renter share with Democratic registration was +0.85 in 2018 and +0.68 in 2026. Its correlation with September Democratic ballots per 1,000 registered voters moved from +0.35 to −0.08. The registration geography remained much more concentrated in places with many renters. Contest competitiveness varies across dates.

## 2. Where did Markey actually receive more votes?

Markey’s statewide share of named votes rose from 55.43% to 64.89%. His total fell from 782,694 to 580,628. The opposing candidate’s total fell even further, from Kennedy’s 629,359 to Moulton’s 314,198. Comparing the two contests shows which side of the fraction changed.

| Area | 2020 share | 2026 share | Markey vote change | Opponent vote change | Markey votes per 1,000 registered, change |
|---|---:|---:|---:|---:|---:|
| Massachusetts | 55.4% | 64.9% | −202,066 | −315,161 | −55.7 |
| Essex | 54.6% | 56.1% | −22,504 | −21,490 | −52.7 |
| Plymouth | 47.6% | 64.2% | −5,650 | −28,085 | −28.1 |
| Bristol | 35.9% | 64.3% | +2,092 | −36,084 | −7.7 |
| Lowest 2000 college group, 50 places | 39.6% | 68.8% | −1,226 | −81,353 | −16.5 |
| Highest 2000 college group, 83 places | 66.1% | 60.7% | −104,559 | −33,267 | −114.1 |

These are pooled counts and rates. The education groups divide towns by their cumulative share of Massachusetts adults in 2000, keeping each town intact. The opponent columns compare two different candidates. [All counties and five education groups](markey_groups.csv)

**In 271 places Markey gained share. In 221 of those places his vote count fell, and in 258 his votes per 1,000 registered voters fell.** Only 13 towns statewide recorded an increase on the latter measure. Five were in Bristol County (Acushnet, Fall River, Freetown, Somerset and Swansea). Four formed a second cluster in Berkshire County (Adams, Clarksburg, Florida and North Adams). The other four were Carver, New Braintree, Wales and Winchendon. Some have few voters. The geographic concentration is a lead for a precinct study.

| Municipality | BA or higher, 2020–24 | Share change, points | Markey votes, 2020 → 2026 | Change per 1,000 registered |
|---|---:|---:|---:|---:|
| Lawrence | 16.8% | +43.2 | 2,525 → 2,298 | −12.9 |
| Andover | 75.6% | −11.5 | 5,052 → 3,114 | −83.3 |
| Marblehead | 78.3% | −23.8 | 3,935 → 1,917 | −130.9 |
| Brockton | 22.3% | +42.0 | 5,253 → 5,530 | −10.5 |
| New Bedford | 17.0% | +37.8 | 3,790 → 4,425 | −3.4 |
| Fall River | 16.4% | +41.2 | 2,441 → 3,418 | +5.7 |

Lawrence and Andover share a border. Their swings were 54.7 points apart. In Brockton and New Bedford the raw vote count rose, while the registration rolls grew faster. Fall River gained on all three measures. [Town counts, rates and swings](markey_towns.csv)

### Which side of the ballot accounts for the swing?

Changing one count at a time shows how much Markey’s own votes and the opposing candidate’s votes contributed to the change in Markey’s share. The two possible orders give different answers because both counts affect the denominator. The table averages the two orders and reports percentage points. Components sum to the swing before rounding.

| Area | Markey count | Opponent count | Total share change |
|---|---:|---:|---:|
| Massachusetts | −6.96 | +16.41 | +9.46 |
| Essex | −7.79 | +9.22 | +1.43 |
| Plymouth | −3.10 | +19.65 | +16.55 |
| Bristol | +1.55 | +26.84 | +28.39 |
| Lawrence | −1.87 | +45.06 | +43.19 |
| Marblehead | −17.71 | −6.12 | −23.82 |
| Brockton | +1.04 | +41.00 | +42.04 |
| Fall River | +7.31 | +33.90 | +41.21 |
| New Bedford | +3.41 | +34.35 | +37.76 |

Bristol’s result splits roughly 95% to the smaller opponent count and 5% to Markey’s own gains. This is arithmetic across different elections. It does not establish why fewer people voted for Moulton than for Kennedy. Across the lowest and highest 2000 education groups, the swing gap was 34.65 points. Opposing vote counts accounted for 22.90 points of that gap and Markey counts accounted for 11.75.

### How much of the education relationship was on each side?

The [district-adjusted models](markey_gradients.csv) compare towns differing by **10 percentage points in college attainment**. They hold log population density, the 2016 Democratic presidential share and exposure to each candidate’s House district fixed. Each row uses a separate regression on the towns in that area. The final column adds Markey’s 2020 share to account for different starting positions.

| Area | Towns | Markey count component | Opponent count component | Total swing difference | Also holding 2020 share fixed |
|---|---:|---:|---:|---:|---:|
| Massachusetts | 351 | −2.13 | −4.27 | −6.40 | −4.33 |
| Essex | 34 | −1.93 | −4.07 | −5.99 | −3.86 |
| Plymouth | 27 | −2.83 | −4.67 | −7.50 | −2.43 |
| Bristol | 20 | −3.14 | −3.39 | −6.54 | −1.81 |

**About two thirds of the statewide education gradient was on the opposing side.** The same regression with votes per registered voter in each component instead of raw counts splits the −6.40 points into −1.61 from Markey and −4.79 from his opponents. Normalization changes the allocation because registration grew unevenly. Total share change is identical either way.

The statewide model including education fits 90.8% of weighted town variation in the swing. Adding education lowers error in counties omitted from fitting from 11.36 to 4.91 points. Omitting each county in turn gives slopes from −6.53 to −6.18 points. Substituting 2000 education gives −6.95. These regional samples are small. After adding the starting share, Bristol’s estimate ranges from −3.18 to −0.04 when omitting one town at a time. Starting share is part of the swing itself, so that specification answers a narrower question about places that began at similar support levels.

The [town](markey_towns.csv) and [group](markey_groups.csv) files contain the count and rate splits. In the gradient file, columns for the swing and its components are differences per 10 points of college attainment. The model uses the geometric mean of the two named-vote totals as the weight, an intercept and identical regressors for the swing and each component. This makes their slopes additive. The standard atlas estimate of −6.80 uses density and prior presidential share without the House district variables.

### Does the policy hypothesis still help?

Across towns, Markey’s swing correlated −0.72 with the change in Democratic presidential share from 2020 to 2024. After adjusting for college attainment, density, the 2016 Democratic presidential share and the three candidates’ former or recent House districts, that relationship fell to −0.18. Adding presidential change made errors 4.9% larger when predicting counties omitted from estimation.

The [economic versus civil-rights contrast](../dimensions/README.md) is more informative about **relative candidate choice** than **Markey votes per registered voter**. The following models add one factor at a time to those same controls.

| Additional factor | Adjusted r with Markey share change | Change in prediction error | Adjusted r with Markey votes per 1,000 change |
|---|---:|---:|---:|
| Higher economic support relative to civil rights, six questions | +0.38 | 6.8% lower | −0.04 |
| Earlier contrast using questions through 2018 | +0.25 | 0.9% lower | +0.04 |
| Income per person | −0.14 | 0.3% lower | −0.16 |
| Manufacturing employment | +0.02 | 0.2% higher | −0.17 |
| Renter share | −0.01 | 1.0% higher | +0.03 |

The six-question score includes post-2020 votes. When Essex, Plymouth and Bristol are all removed, its adjusted correlation with Markey’s share change remains +0.27 but the prediction benefit disappears (0.9% higher error in the other 11 counties). The education association survives the same exclusion, with adjusted r of −0.90. The apparent policy relationship is geographically uneven. The vote totals cannot distinguish mobilization, abstention, migration or candidate switching.

## 3. Other patterns that travel across town lines

| Census measure and election outcome | Weighted r | Adjusted r | Adjusted r across neighbors | Held-out error reduction |
|---|---:|---:|---:|---:|
| Age 65+ and 2026 Democratic September ballots per 1,000 | +0.29 | +0.56 | +0.40 | 14.4% |
| Growth in age 65+ and change in that rate, 2006–26 | +0.44 | +0.40 | +0.24 | 7.8% |
| Poverty and 2026 November turnout | −0.81 | −0.49 | −0.52 | 12.7% |
| Renter share and 2026 Q7, allowing homes on smaller lots | +0.86 | +0.45 | +0.37 | 10.6% |
| Renter share and 2026 Q4, election day registration | +0.69 | +0.47 | +0.42 | 11.5% |
| Cycling to work and Warren’s 2020 presidential primary share | +0.80 | +0.62 | +0.55 | 23.3% |
| Cycling to work and 2020 Q2, ranked choice voting | +0.75 | +0.49 | +0.46 | 14.7% |

**Aging and primary participation.** In the 2026 model, a five-point higher share of residents aged 65+ corresponded to about 22 more Democratic ballots per 1,000 registered voters. Adding Democratic registration share, poverty and exposure to a competitive Democratic House primary reduces that estimate to 19. The expanded relationship was positive on nine of ten September dates with registration data. In 2018 it was near zero. The aging comparison uses 2000 and 2020–24 Census data with 2006 and 2026 election results. Test whether the pattern also appears in voter-file age distributions or age-specific turnout surveys.

**Poverty and turnout.** Across all six Novembers with turnout data from 2016 through 2026, weighted correlations ranged from −0.90 to −0.80. Adjusted correlations ranged from −0.66 to −0.49. Each year the fitted difference for five additional percentage points of poverty was roughly 3.5 to 4.3 percentage points lower turnout. Check registration-list maintenance, housing turnover and differences in voting methods before assigning a cause.

**Housing and electoral reform.** For the smaller-lot question the renter association survives an additional control for income per person (adjusted r +0.38, lower error in 13 of 14 counties). The education result is fragile. It goes from +0.16 raw to +0.10 adjusting for density alone and −0.71 when prior presidential share is also held constant. Conditioning on partisanship changes the comparison substantially. A useful next test would match zoning rules and recent building permits to these results.

**The cycling signal warrants a closer look.** The 2015–19 ACS estimated zero bicycle commuters in 173 towns. Some estimates are noisy, and a few university towns carry substantial weight. Excluding Edgartown, Cambridge, Provincetown, Somerville and Brookline, the five highest shares, still gives adjusted r +0.57 for Warren. Giving every municipality equal weight lowers the raw correlation to +0.41. On the full sample, adding college housing, renter share, transit, graduate degrees, two age bands, income per person and education/health/social services employment leaves +0.42 for Warren and only +0.14 for ranked choice. Cycling may capture aspects of urban form or local institutions. A comparison of similar neighborhoods within cities could separate these explanations.

**Income and economic questions.** After adjusting for college attainment, density and past presidential voting, higher income per person tracked lower Yes shares for the 2022 surtax (−0.63), 2024 rideshare bargaining (−0.47) and 2026 public counsel bargaining (−0.45). The 2024 tipped wage question was much weaker (−0.08). A single economic score can hide differences between questions.


## How to use and reproduce the screen

Open [index.html](index.html) in a browser. Pick a preset, or choose a Census measure, election category and result. Select **Change over time** for a change-on-change comparison. Click a town to keep it selected and open its list of neighbors. The ranking can hold either map fixed. Use **Save this pair as CSV** to export all 351 towns and the regression weights. The report works offline. Links to the other files require the surrounding directory.

From the repository root, run `uv run python scripts/census_atlas.py` with the existing aggregate inputs and then `uv run python scripts/analyze.py --check`. The full analysis also builds the atlas. The [source manifest](../../data/raw/_manifest.csv), [data limitations](../../docs/DATA_GAPS.md), [election calendar](../../docs/PRIMARY_CALENDAR.csv) and [ballot question codebook](../policy/codebook.csv) document provenance.

### Coverage and timing

* The [45 characteristics](features.csv) describe age, education, housing, income, poverty, population density, work, commuting, race and ethnicity, nativity and citizenship. The Census sources are the [decennial municipal series](../../data/processed/census/decennial_municipal.parquet), [2000 SF3](../../data/processed/census/dec2000_sf3_municipal.parquet) and [five-year ACS estimates](../../data/processed/census/acs5_municipal.parquet). Boundaries come from the [MassGIS municipal file](../../data/processed/geography/ma_municipalities.geojson). All joins use town ID.
* Use the latest complete window ending by election year from 2000, 2005–09, 2010–14, 2015–19 and 2020–24. Early elections through 2008 use 2000. College housing and vacancy use the decennial data from the window end’s decade. Density uses log base two of population per square mile on a constant 2020 land area. Dollar levels are contemporaneous dollars. Changes in dollars are changes in within-window municipal percentile rank. Demographic percentages use the source table’s universe, including ages 25+ for education, occupied housing units for renters and workers 16+ for commuting. Changes in definitions, especially for employment and racial identification, limit long-run comparisons.
* The [414 election measures](outcomes.csv) include 77 candidate shares in 30 contested statewide Democratic primaries, 30 primary blank rates, both Yes and blank rates for 54 ballot questions, 25 general election results, 36 registration measures, 22 November turnout and voting method measures, 66 primary participation measures, 23 relative primary weights and 27 electoral changes. Candidates need 5% of named votes statewide. The series of candidates is selective. Repeated candidates can run for different offices. The Senate series includes only races with both major parties. Changes in electoral shares use percentage points.
* The full file has 18,630 comparisons of Census levels with electoral outcomes and 1,211 comparisons of changes on both sides. Four decennial comparisons with no new observation drop out. Missing income estimates are Gosnold in 2015–19 and Gosnold and Monroe in 2020–24. New Ashford has no two-party primary denominator in September 2000. Pairwise exclusions leave 349–351 towns. A fixed 2000 comparison within each row uses its available sample.
* The atlas uses separate scales. For levels, breaks come from fifths of the distinct estimates so tied values stay together. For changes spanning zero, the three nonpositive bins separate the bottom 35% and 75% of negative values and the remainder through zero. The two positive bins split at their median. Bounds are rounded for readability. Positive and negative colors describe direction alone.

### Denominators and models

* Candidate shares divide by all named votes in that race. General election shares use Democratic plus Republican votes. Yes shares use Yes plus No, without recoding the policy direction. Blank rates and presidential no-preference rates use all ballots in the contest. Party balance uses the sum of the two parties’ primary ballots. Registration shares, turnout and per-1,000 rates use all registered voters on that election date, including those in other parties. November voting methods use ballots cast. The [municipal panel](../municipal_panel.csv) uses one statewide office or aggregated district fragments when official party ballot counts are unavailable. No primary voting-method columns enter the screen.
* Relative Democratic primary weight is 100 × (a town’s statewide share of Democratic primary ballots divided by its statewide share of Democratic comparison votes, minus one). Zero is parity. Its weight is the town’s Democratic comparison vote count. Other weights are the denominators above. Differences use the geometric mean of both endpoint denominators. The [fixed series](trends.csv) instead use 2000 characteristics and 2000 adult weights throughout.
* In [correlations.csv](correlations.csv), `r` is weighted Pearson correlation. `town_r` weights all towns equally. `fixed_2000_r` substitutes the 2000 characteristic with the usual electoral weights. `precision_r` drops reported ACS margins of error over 10 percentage points or 25% of the estimate for dollars. Unavailable margins supply no filter. This check is crude, especially for rare attributes such as cycling. It does not propagate measurement error.
* For `partial_r`, regress each side on the same controls using the same weights, then correlate residuals. Include an intercept, BA or higher, log density and Democratic two-party presidential share from the election strictly before the outcome or its starting year, when available. Omit the tested characteristic from controls. The level model for a swing uses the endpoint Census level. For change-on-change, use baseline college attainment and density, the starting characteristic and starting electoral outcome, and the earlier presidential share if available. Avoid duplicate controls. The `slope` is in electoral units per unit of the tested characteristic. This is a descriptive comparison, including when a Census window overlaps the outcome.
* `county_r` also allows each county its own intercept. `without_boston_r` refits without Boston. `loo_min` and `loo_max` bound adjusted correlations after dropping each county in turn. `neighbor_r` uses differences on the [890 municipal borders](borders.csv) sharing at least 100 meters of boundary in EPSG 26986, before map simplification. Difference the controls too, fit through the origin and use harmonic mean weights for each pair. This is equivalent to including both directions of each comparison. Gosnold and Nantucket have no qualifying neighbor. Nearby towns share many influences and a town may appear on multiple edges. These are dependent comparisons.
* Train the controls alone and then the controls plus one characteristic on all but one county. Repeat across all counties. Pool held-out squared errors with electoral weights, then take the square root of their weighted mean. The results are `base_rmse` and `rmse`. Positive `improvement` means 100 × (1 − rmse / base_rmse) percent lower error. `counties_better` counts counties with lower error. These are geographic checks within the observed elections. They do not validate future elections. The same 351 municipalities recur, most measures overlap and many candidates are direct complements. The highlights were chosen after screening. No claims of statistical significance or independent replication follow from these rankings.
* [Follow-ups](followups.csv) use the same diagnostics. Markey’s district model adds town voting exposure to the 2012 Fifth, 2018 Fourth and 2024 Sixth congressional districts using [House ballot fragments](../choices/markey_towns.csv). The education test omits BA from the baseline and the other district tests include it. The regional check drops the three focal counties before fitting. The expanded age model adds the Democratic enrollment percentage, poverty and share of local Democratic House primary ballots in competitive districts. The cycling model with local context adds the eight measures described above, with age bands 18–29 and 30–44. The Q7 income model for renters adds income per person to the standard controls. The alternative education models use only the controls named in their labels.
