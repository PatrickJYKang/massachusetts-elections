# Does one left–right score explain Massachusetts Democratic primary coalitions?

[Interactive town comparison](index.html) · [All model results](validation.csv) · [Municipal scores](town_scores.csv) · [Reproduction script](../../scripts/dimensions.py)

**Verdict.** A common left–right tendency dominates municipal ballot voting. A second difference, the relative strength of labor and redistribution measures compared with civil-rights measures, helps distinguish primary coalitions that the common score misses. It is particularly useful for Ed Markey’s changing support. Education and local political geography capture much of that information too. The evidence supports a two-dimensional description of places. The data cannot identify an independent ideological cause or establish that individual voters belong to fixed factions.

## A comparison that a single score misses

In the six-question comparison, New Bedford and Marblehead are only 0.05 standard deviations apart on the overall score. Their relative economic and civil-rights scores differ by 3.40 standard deviations.

| Vote | New Bedford | Marblehead |
|---|---:|---:|
| Earned sick time, 2014 | 71.1% | 52.8% |
| Surtax on income above $1 million, 2022 | 53.3% | 45.7% |
| Collective bargaining for rideshare drivers, 2024 | 58.8% | 48.7% |
| Raising the tipped minimum wage, 2024 | 39.4% | 31.8% |
| Retaining gender identity protections, 2018 | 61.1% | 74.4% |
| Retaining driver’s license eligibility regardless of immigration status, 2022 | 49.2% | 58.2% |
| Markey vs. Kennedy, 2020 | 32.5% | 63.2% |
| Markey vs. Moulton, 2026 | 70.2% | 39.4% |

These examples illustrate the pattern. Both towns helped motivate the question, so the tests below cover every municipality and explicitly check what happens when the three focal counties are excluded from estimation.

## Profiles built without candidate results

“Higher” and “lower” mean above and below the adult-population-weighted town average in that domain. They need not indicate a majority on any question. Results pool named-candidate votes within each group. These are descriptive quadrants, with no assumption of four natural clusters.

| Economic support | Civil-rights support | Towns | Sanders 2020 | Warren 2020 | Markey 2020 | Markey 2026 | Markey change |
|---|---|---:|---:|---:|---:|---:|---:|
| Higher | Higher | 83 | 28.7% | 29.4% | 65.6% | 70.9% | +5.4 |
| Higher | Lower | 18 | 34.1% | 14.8% | 41.8% | 70.5% | +28.7 |
| Lower | Higher | 51 | 19.8% | 22.0% | 61.2% | 56.5% | −4.7 |
| Lower | Lower | 199 | 26.2% | 15.8% | 48.1% | 62.0% | +13.8 |

In 2020, the two mixed groups favored different candidates in the presidential contest, too. Sanders outpolled Warren by 19.2 points in the higher-economic, lower-civil-rights group. Warren edged him by 2.3 in the opposite group. Their statewide presidential primary took place six months before the Senate primary.

**Essex, Plymouth and Bristol.** Five municipalities scored higher on economics and lower on civil rights. In Lawrence, Lynn, Brockton, Fall River and New Bedford combined, Markey went from 35.4% to 69.7%. Among the 13 with the opposite profile, including Marblehead and Hingham, he fell from 61.0% to 51.6%. The other 63 municipalities are outside these two groups. The groups differ in population, turnout, education and proximity to challengers. [Profiles](profiles.csv)

### Could later ballot questions be driving the contrast?

Using only measures decided through 2018 changes the groups. In the resulting 15 higher-economic, lower-civil-rights towns Markey gained 24.2 points. In the opposite 33 he lost 2.5 points. This check predates both Senate contests, but the older items measure a somewhat different mix of policies.

## Does the division appear in the questions themselves?

To construct the primary comparison, we selected the six policies above for their content from the [54-question codebook](../policy/codebook.csv). They are proxies for labor power, redistribution, and civil inclusion. Neither “economic populism” nor all of cultural liberalism is directly observed. The six were chosen after the initial study, so this is an exploratory test. Percentages use valid yes plus no votes.

* The average town correlation among economic questions was **0.91**, the two civil-rights questions correlated **0.91**, and the average across domains was **0.73**. The domain scores correlated **0.78**.
* Unsupervised principal components of the six standardized items put all six on the same side of the first component, explaining **84.7%** of the variation. The second explained **10.3%** and separated all four economic questions from both rights questions. The largest second-component loading in absolute value was 2018 Q3. These percentages describe variation across town ballot results.
* Leaving one question out and predicting it from the others, the two-score model beat a single average on five of six. The exception was 2022 Q4. Dividing the six measures into four and two in all 15 possible ways, the hypothesized grouping had the lowest average primary error, but the runner-up was close (8.46 versus 8.55). This ranking is a sensitivity check, not a significance test.

[Issue selection](items.csv) · [Correlations](structure.csv) · [Component loadings](loadings.csv) · [Unseen questions](item_validation.csv) · [Alternative groupings](alternative_splits.csv)

## Out-of-county validation

For each contest, estimate the relationship between town scores and candidate shares using 13 counties. Evaluate in the omitted county. Repeat for all 14 and combine the held-out errors. Each contest has its own fitted coefficients. The models use results elsewhere from the same election, so they test geographic generalization rather than election forecasting.

| Test | One score | Two scores | Error reduction |
|---|---:|---:|---:|
| 27 competitive regular primaries, 2000–26, six modern measures | 9.32 | 8.46 | 9.3% |
| Same with baseline BA attainment and density | 7.79 | 7.82 | −0.4% |
| Same with education, density, manufacturing, income and prior voting controls | 7.56 | 7.59 | −0.4% |
| 11 primaries with strictly earlier measures, 2016–26 | 8.30 | 7.68 | 7.5% |
| Markey 2020, modern measures | 9.55 | 6.23 | 34.7% |
| Markey 2026, modern measures | 6.73 | 4.69 | 30.3% |
| Markey change, modern measures | 13.97 | 7.18 | 48.6% |
| Markey change, only pre-2020 measures | 14.66 | 8.57 | 41.5% |
| Markey change, modern measures and full controls | 4.75 | 4.08 | 14.2% |
| Markey change, pre-2020 measures and full controls | 4.92 | 4.94 | −0.4% |

The two scores improved on the common average in **20 of 27** regular contests and on **11 of 14** dates when averaging offices on the same date. The mean gain was 0.86 points, or 0.72 excluding the two regular Markey primaries. Using a single score learned from training counties’ primary maps reduced the two-score advantage to 5.3% (16 of 27). Two scores also beat a quadratic common score by 8.4% and a single principal component by 10.9%. The two leading principal components together were close to the specified model (8.51 vs. 8.46).

The strictly earlier test improved in 7 of 11 contests on 5 of 6 dates. Omitting both Markey contests reduced its average gain to 0.22 points. Predictive gains vary substantially. For instance, the modern scores reduced error by 25.0% in the 2020 presidential primary and raised error by 4.5% in 2016.

### A stronger regional test

Withhold all 81 Essex, Plymouth and Bristol municipalities together. Estimate Markey’s change in share from the other 270 towns, with no demographic or district controls. Results below use the same held-out predictions throughout.

| Target geography | Modern one | Modern two | Through 2018 one | Through 2018 two |
|---|---:|---:|---:|---:|
| All three together | 16.99 | 8.47 | 17.52 | 11.38 |
| Essex | 17.87 | 10.19 | 17.54 | 10.27 |
| Plymouth | 14.33 | 4.05 | 14.76 | 5.43 |
| Bristol | 18.10 | 8.68 | 20.30 | 17.20 |

Using only pre-2020 measures, the combined score predicted gains of 8.7 points in Brockton and 10.9 in Hingham. Separating the scores predicted +30.9 and −3.9. Actual changes were +42.0 and −3.7. The second model still missed some large swings, particularly in Bristol. [Regional errors](regional_error.csv) · [Predictions by municipality](held_out.csv)

### What does education explain?

The economic-minus-civil-rights score correlated −0.81 with baseline BA attainment and +0.85 with Markey’s swing statewide. The corresponding correlations with swing were +0.95 in Essex, +0.98 in Plymouth and +0.92 in Bristol. These are adult-population-weighted descriptive correlations. Their size does not establish a causal channel.

For Markey’s change, demographics, 2016 Democratic presidential voting and prior House districts alone yielded 4.88 points of held-out error. Adding the two modern dimensions lowered it to 4.08. With the older questions that incremental benefit disappeared. The best-supported interpretation is that policy voting identifies a geographically important divide that overlaps with education and district ties. We cannot tell what share of the reversal came from candidate appeal, changing participation or individual persuasion.

## Model details and checks

1. Standardize each oriented issue using 2000 adult population weights. Average within domain and standardize each domain again. The single predictor is the standardized sum of the two domains. The second adds the standardized difference, economic minus civil rights. This spans the same space as separate domain scores. County tests recompute every scaling factor, principal component and learned direction on training towns. Whole-state scores are for descriptive displays.
2. In the prior-only comparison, the eligible economic items are the four modern items plus 2006 Q3 on family child care bargaining. The civil items add opposition to 2000 Q2 on disenfranchisement and 2002 Q2 on replacing transitional bilingual education. Keep only items from earlier years and require two per domain. The fixed pre-2020 check uses the two economic and three civil items available through 2018. The modern analysis is explicitly retrospective, including for older races.
3. Use the [existing contest screen](../choices/competition_screen.csv) requiring two active candidates with at least 10% of named votes. Exclude specials and the 5%-only race from summary means. Fit weighted least squares to all individual named shares, including minor candidates in each selected field. Use named votes as weights. For each municipality sum squared point errors over candidates and divide by two, then take the square root of the weighted mean across towns. In a two-way contest this is ordinary vote-weighted RMSE for either candidate. For multiple candidates this is a joint loss for the whole field. Compare models on identical fields and average the resulting errors equally across contests. Predictions are unconstrained linear estimates.
4. The Markey change is a separate model on 2026 share minus 2020 share, weighting towns by the geometric mean of the two named-vote totals. The district controls use 2018 House ballot shares in Kennedy’s 4th, 2024 shares in Moulton’s 6th and 2012 shares in Markey’s former 5th. In single-year Markey models, include only that year’s challenger and Markey. The additional context variables are 2000 manufacturing and education shares, log density, 2016 presidential two-party returns and 2015–19 ACS education and within-state income rank. Missing income rank is set to 50. Some controls postdate early races and are retrospective.
5. Deleting every municipality touching any of the three House districts leaves 254 places. The modern two-score swing error falls from 11.20 to 5.26, and the pre-2020 one from 11.40 to 6.38. Repeating the entire holdout comparison after deleting each county from both training and testing leaves the unadjusted modern cross-contest gain between 0.68 and 0.91 points. Dropping any one of the six questions leaves gains of 0.72 to 0.87 points. These ranges measure sensitivity, not confidence intervals. Elections share dates and counties, making simple independent-observation tests inappropriate.
6. The learned benchmark fits a single direction in the two-score plane to the 27 training-county primary maps, standardizing each contest’s total variation and using fixed adult weights. Each contest then gets its own weighted slope and intercept on that common direction. Variants test only labor questions, broader tax and personal liberty questions, the two 2022 measures on the same ballot, equal town weights and excluding Boston.

[Summary](summary.csv) · [Per-contest comparisons](validation.csv) · [Associations](coefficients.csv) · [Regional correlations](region_correlations.csv) · [County sensitivity](county_deletion.csv) · [Question sensitivity](drop_one_question.csv)

Run `uv run python scripts/dimensions.py` at the repository root using the existing aggregate tables. The [interactive comparison](index.html) works offline. Run `uv run python scripts/analyze.py --check` to verify the study, including reconstruction of the held-out Senate errors. No individual survey or voter files are used in this test.
