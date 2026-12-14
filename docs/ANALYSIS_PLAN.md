# Who shapes the Massachusetts Democratic electorate, 2000–2026?

**Start with a test of political influence.** Which places supply a disproportionate share of the people who choose Democratic nominees? Has that advantage grown, and do the places gaining influence favor the same candidates and policies?

Suppose a group of towns gained four percentage points of the statewide Democratic primary vote. If its share of November Democratic votes also rose four points, the broader coalition moved with it. If its November share stood still, those towns gained a distinctive voice in nominations. Each story calls for a different explanation.

This is a research design. The [primary calendar](PRIMARY_CALENDAR.csv) records the coverage checks completed so far. The hypotheses below remain open.

### Predictions to test

| Hypothesis | What would weaken it? |
|---|---|
| Towns with high college attainment in 2000 have gained influence in Democratic nominations relative to older industrial cities. | Their advantage was already as large in the early cycles, or their gains simply track November Democratic votes. |
| A widening education divide cuts across the divide between metropolitan and rural Massachusetts. | Differences disappear within density groups or depend on Cambridge and a handful of college towns. |
| The towns that favor socially liberal positions form a different coalition on taxes and labor. | The same towns line up in essentially the same order across issue areas and elections, even after accounting for general-election partisanship. |
| Massachusetts Democrats have moved toward more liberal self-identification faster than Democrats elsewhere. | The gap was already present in the earliest comparable surveys and the two groups subsequently moved together. |

## 1. Define the electorates

Use all 351 cities and towns as the common geography. Follow four populations in parallel.

| Population | Measure | Question it answers |
|---|---|---|
| Democratic primary participants | Democratic ballots cast, including blanks and no preference | Who shows up to nominate candidates? |
| Democratic general-election coalition | Votes for the Democratic presidential or gubernatorial ticket | Where does the party get its November votes? |
| Enrolled Democrats | Democratic registrations at the relevant deadline | Where is formal party membership concentrated? |
| Self-identified Democrats | Survey respondents identifying as Democrats, then a second estimate including Democratic leaners | How do Democrats describe their own politics? |

[Massachusetts permits unenrolled voters to select a party ballot](https://www.sec.state.ma.us/divisions/elections/voting-information/vote-primary.htm). A town's Democratic ballots divided by its enrolled Democrats cannot measure turnout among party members. As additional benchmarks, track all November ballots, all registrants and adult residents. Compare Republican primary geography where both party totals are complete to test whether a pattern is common to primary participation.

## 2. Build comparable election series

Build one row per `town_id` and primary date from [municipal returns](sources/electionstats.md), then join [enrollment and turnout](sources/registration_turnout.md). Retain exact contest IDs, source flags and denominators. The calendar contains **8,073 town–date observations** when expanded.

| Series | Coverage | Main comparison |
|---|---|---|
| Regular September state primaries | 14 dates, 2000–2026 | Compare 2000–2006, 2008–2018 and 2020–2026. Each period balances presidential and midterm years. |
| Presidential primaries | 7 dates, 2000–2024 | Show every cycle. Compare competitive fields separately from incumbent renomination years. |
| U.S. Senate specials | December 2009 and April 2013 | Match to their own January 2010 and June 2013 general elections. Keep separate from regular trends. |

**Count each ballot once.** Use the Secretary's Democratic party ballot count where available. On all five overlapping dates it matches PD43+ municipal totals in all 351 towns. Otherwise take one statewide office's `Total Votes Cast`. For September 2004 and 2016, sum U.S. House district pieces within town, including blanks. Repeat the analysis excluding those dates. Several offices on one ballot provide separate candidate choices but only one observation of participation.

Pair each regular primary with that November's presidential or gubernatorial vote. Estimate trends separately by November office before combining them with equal weight per election. Compare the same office in primary and general elections when possible, especially for Senate races. Record primary competition in both parties, incumbent status, candidate withdrawals and contested local House races before looking at town patterns.

For all November voters, use official town ballot counts from 2016 onward. For earlier years use the top office's total including blanks, flag it as a proxy and check the discrepancy against statewide turnout. Repeat with the same proxy throughout to test the effect of switching sources.

## 3. Measure persistence and change on the same map

For each town or region, calculate its share of statewide Democratic primary ballots **P**, its share of statewide Democratic November votes **G**, and its share of all November ballots **A**.

| Measure | Interpretation |
|---|---|
| P | The place's weight in choosing the nominee |
| P − G | Extra or missing percentage points of influence in the primary relative to the Democratic November coalition |
| G − A | How concentrated November Democratic support is there relative to all November voters |
| ½ × sum of absolute town gaps between P and G | Share of the statewide primary distribution that would need to move across towns to match November Democratic geography |

Use the identity **P = A + (G − A) + (P − G)** to account for each region's gains or losses over time. Break changes in A down further by comparing them with changes in registration and population shares where observed. Also report the local Democratic two-party vote share. A place can become more Democratic while contributing fewer of the state's Democratic votes.

**Fix the geography first.** Group towns by 2000 college attainment and population density, using statewide adult-population-weighted quintile cutoffs for each. Keep membership fixed. Compare Boston, the rest of its 2020 metro area, other metro areas and towns outside them using the [town crosswalk](../data/reference/ma_municipalities.csv) and fixed NECTA definitions. Show individual trajectories for Cambridge, Newton, Lowell, Lawrence, Worcester, Springfield, Fall River, New Bedford and Amherst. Map every town alongside a chart sized by ballots so large land areas do not dominate the story.

Define industrial places using the highest quintile of the 2000 manufacturing employment share, and report the city subset using a fixed 2000 population threshold of 35,000. Show the continuous relationship as well. Cross-tabulate education and manufacturing because the groups can overlap. Then update town characteristics while holding primary weights fixed to see how much of the education shift reflects places themselves changing.

**Distinguish a longstanding gap from a new one.** Plot every election and compare early and late average gaps, town rank correlations and the number of cycles each region stays above or below its benchmark. Quantify how much of the early–late change survives removing one election at a time. In particular, compare 2002–2006 with 2022–2026 for gubernatorial years, and rerun without 2020. A persistent gap can coexist with a widening one.

## 4. Test whether political preferences align with those places

### Within the Democratic primary

Start with candidate names and local vote shares. Select contests using statewide field size and competition, independently of their municipal maps. Include all regular statewide Democratic contests with at least two active candidates each taking at least 10% of named-candidate votes. Show sensitivity to a 5% cutoff. Keep low-competition dates in the participation study.

| Comparison | What to test |
|---|---|
| Bradley–Gore in 2000, Obama–Clinton in 2008, Sanders–Clinton in 2016, the 2020 presidential field | Do the same places cluster together across different choices? Keep Sanders and Warren separate in 2020 before testing a combined share. |
| 2002, 2006, 2014 and 2018 gubernatorial primaries and contested down-ballot races | Does the presidential pattern carry into state politics? Compare offices on the same ballot, checking blanks and local ties. |
| Markey against Lynch in 2013, Kennedy in 2020 and Moulton in 2026 | With one candidate and office held constant, where did his coalition persist or shift? Test prior congressional districts, incumbency, opponent geography and special-election turnout. |

Calculate each candidate's share of named-candidate votes minus their statewide share. Compare these deviations across contests with weighted correlations and maps. Check hometown effects by excluding candidates' former constituencies. Use reported district votes for split towns where possible. Land shares cannot allocate votes.

Before assigning ideological labels, document issue positions, contemporary endorsements and survey evidence independently of local results. Keep unclear races descriptive. Use [Voteview](sources/voteview.md) for legislative records only. A recurring coalition could reflect organization, biography, age or local loyalties. Test whether it also recurs across policy questions and survey groups.

### Policy preferences in the surrounding communities

Review all **54 statewide ballot questions** using their [wording and summaries](sources/ballot_questions.md). Record what a yes vote changes, the policy dimension, comparison items and coding confidence before mapping. Use votes for the specified policy divided by yes plus no. Report blanks separately. Keep ambiguous and institutional questions separate from directional scores.

* **Taxes and public services.** Compare opposition to income-tax abolition in 2002 and 2008. Use the 2022 surtax and 2026 revenue limit as related but distinct tests.
* **Labor and redistribution.** Compare 2014 earned sick time with the 2024 driver unionization and tipped-wage proposals. Look for places that support labor protections yet differ on taxes.
* **Civil rights and social policy.** Examine 2018 gender identity protections and 2022 driver's license eligibility separately. Compare 2016 support for legal retail marijuana with 2026 opposition to repeal, recording the differences in wording and policy.

For each question, compare towns with similar November Democratic vote shares but different primary participation gaps. Measure whether the association persists after accounting for education and density. As a direct illustration, weight the **same** town policy results first by P and then by G. Their difference shows how much the geography of nomination favors communities with a particular policy profile. Ballot questions capture the wider electorate. They cannot reveal how Democratic primary participants voted individually.

### Direct evidence about voters

Use three outside sources, each with its own population and time span. These are proposed additions to the local data.

1. Check access, wording and sampling in [Roper's primary exit poll archive](https://ropercenter.cornell.edu/exit-polls/state-primary-exit-polls) for Massachusetts Democrats in 2000, 2004, 2008 and 2016, plus [Edison's published 2020 breakdown](https://www.washingtonpost.com/elections/election-results/massachusetts-democratic-primary-live-results/). Compare self-described ideology and education only where categories and early-vote coverage allow.
2. Use the [Cooperative Election Study cumulative file](https://cces.gov.harvard.edu/explore) and [2006–2024 guide](https://sda.ist.berkeley.edu/sdaweb/docs/ces-cumulative-2024-v10/DOC/guide_cumulative_2006-2024.pdf) to compare Massachusetts Democratic identifiers with other Massachusetts residents and Democrats elsewhere in New England and the U.S. Track the full `ideo5` distribution, including uncertainty responses, using `pid3` and then `pid3_leaner`. Pool adjacent cycles if needed, normalize survey weights within year, and report effective sample sizes and intervals. Compare raw trends with trends standardized to a fixed age and education mix. Check repeated issue items for changes in what the label “liberal” means.
3. Compare [UMass's 2020 Senate crosstabs](https://www.umass.edu/poll/media/287/download) with its [2026 Senate poll](https://www.umass.edu/poll/about/reports/2026-08-massachusetts-public-opinion-poll). Check how support for Markey varies by ideology, education and age under comparable survey screens. Treat likely voters as a separate group. Candidate support within an ideological group cannot establish that group's size.

Leave gaps visible when comparable questions are unavailable. These repeated surveys can show changes in group composition and reported opinions. Tracking the same people's conversions would require longitudinal evidence.

## 5. Separate changing turnout from changing choices

**Lead case study.** What share would Markey have won in 2026 if every town had supplied its 2020 share of the two-candidate vote, while voting as it did locally in 2026?

Let **w** be a town's fraction of statewide votes for the two candidates and **s** its local Markey share among those votes. His statewide share is the sum of w × s. Split the 2020–2026 change exactly, averaging the two possible orders of substitution.

* **Geographic composition** = sum of each town's change in w × its average s across the two elections.
* **Within-town change** = sum of each town's change in s × its average w.

Report both in percentage points, check that they sum to the observed change, and repeat with the 2013 special as a separate comparison. Within-town change includes voter replacement, selective participation and different opponents. It alone cannot establish ideological conversion.

## 6. Validate and report

* **Test explanations.** Model primary ballots per 1,000 registered voters on the 17 dates with enrollment, separately by election type where possible. Compare places by their starting characteristics, then use town and election fixed effects to study changes within places. Interact baseline education and density with period. Add age, income rank, housing tenure, racial and ethnic composition and local competition in stages. Report changes in understandable units and compare registration-weighted with equal-town estimates.
* **Check stability.** Use the [2000 Census and nonoverlapping ACS periods ending in 2009, 2014, 2019 and 2024](sources/census.md). Distinguish the latest available estimates from 2026 measurements. Check margins of error, small towns, spatial clustering, and sensitivity to excluding Boston or one region at a time. Use precincts to examine variation inside cities within verified boundary periods. Avoid linking precinct names across redistricting.
* **Audit counts.** Retain the [source flags](DATA_GAPS.md). Check exact integers because the existing validation permits small differences. For example, the 2008 presidential primary town sum exceeds the metadata by two votes. Verify the flagged September 2000 date, preserve enrollment gaps, avoid the suspect 2026 primary voting-method breakdown and recheck 2026 revisions before release.

**Deliver in order** — first a map and regional table of P, G and A over time, then the Markey decomposition, then a comparison of primary coalitions, policy votes and survey responses. Finish with an evidence table distinguishing durable geographic differences, shifts in participation, changes in local electoral choices and changes in self-reported ideology. Report conflicting results by issue and electorate. A single statewide left–right trend requires comparable direct measures across the periods claimed.
