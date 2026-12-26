# F1 tyre degradation

**Website: https://hughod.com/f1-tyre-degradation/** (pick a track to see its wear curves and pit plans, or an undercut to see why it worked)

Forecasting how much time each F1 stint will lose to tyre wear, before the race, from earlier races and that weekend's practice; then testing the pit plans those forecasts lead to. Every setting was chosen on seasons up to 2023 and scored on 2024-2026.

- **Forecasts miss by 0.95 s a lap on tyres 20 laps old** on 1,702 stints from 2024-26, against 1.48 s if tyre wear is ignored. Most of what's left is noise no forecast can remove.
- **Pit plans pick the same number of stops as the best plan in hindsight in 83% of dry races**, but use the soft tyre far more often than winners do (71% of plans against 30%).
- **Replaying real races with overtaking, the model's plans finish level with the teams' own** (average 5.59 vs 5.58 for top-10 finishers). A safety-car rule adds about 0.3 places to the model's plans, which is promising but doesn't clearly beat the teams yet.
- **Pitting before a rival works about half the time:** the car behind got ahead in 49% of 406 undercuts since 2018, against 22% when the car in front stopped first. The gap, how long the rival waits and tyre wear decide it.
- **Live forecasts:** each race is now forecast before it starts and scored after, timestamped on GitHub. The first was the [2026 Abu Dhabi GP](forecasts/2026/23-abu-dhabi-grand-prix.json): 26 of 30 clean stints finished inside their 80% ranges, but the plan's second tyre (hard) was wrong; the top 10 all used mediums.

Contents: [the data](#the-data) · [the idea](#the-idea) · [how it is tested](#how-it-is-tested) · [findings](#findings-2024-to-2026) · [what I tried](#what-i-tried-to-improve-it) · [live forecasts](#live-forecasts) · [run it](#run-it)

![Tyre wear at Monza and in Hungary, 2026](docs/img/wear_monza_vs_hungary_2026.png)

*Same cars, same season. At Monza the tyres lose about half a second over 50 laps; in Hungary they lose 2-3 seconds within 30. Each dot is a clean-air lap with fuel burn and the driver's pace taken out; lines are the fitted wear curves (compounds with fewer than 150 clean laps aren't drawn). In Hungary the compounds don't wear in the expected order. That's one of the model's weak spots, covered under Findings.*

Every lap of a race, the car gets lighter as fuel burns (faster) and its tyres wear (slower). Untangling the two tells you how fast each compound degrades at each track, and from that, when to pit and on which tyres. This project measures tyre wear lap by lap in every Grand Prix since 2018, tests whether it can be forecast before a race, and tests whether those forecasts lead to good pit strategies.

## The data

Lap-by-lap timing for every race weekend from 2018 to 2026 (lap time, tyre compound and age, stint, pit flags, track status, position, track temperature):

- **194 Grands Prix**, 214,479 laps. 89,389 of them are clean-air laps that show real pace (see below).
- **5,859 long runs** from practice (FP1-FP3) and sprint races: stretches of 5+ race-pace laps on one set of tyres, which is how teams rehearse the race on Friday. That includes 2,121 runs on softs, against only about 250 soft stints in races.
- **Pirelli's compound choice for 173 races (2019-2026)**: which rubber (C0 to C6) was the hard, medium and soft at each race, in `data/compounds.csv` with a source for every row. Most rows come from a list compiled with sources in [MisterKinn/f1-data-analyst](https://github.com/MisterKinn/f1-data-analyst/pull/127), spot-checked against seven Pirelli announcements (all matched). The two missing 2026 races (Las Vegas; the Bahrain GP relocated to Sepang) were added from Pirelli and Formula 1.

## The idea

**One equation per race.** Every clean lap is explained as:

> lap time = driver's pace that race + fuel effect × lap number + compound offset + wear(compound, tyre age)

Wear is a curve (linear plus a bend), fitted separately for soft, medium and hard. Since 2019 those labels mean the softest, middle and hardest tyre Pirelli brought that weekend. In 2018 every compound had its own name (hypersoft to superhard), so each 2018 weekend's three tyres are relabelled hardest to softest the same way.

**How fuel and wear are told apart.** Within a stint, tyre age and lap number go up together, one lap at a time, so the two effects can't be separated there. A pit stop resets tyre age while the lap count keeps going. Because drivers pit on different laps, each race contains enough of those resets to separate the two. (An automated test confirms that if every driver pitted on the same lap, the model could not tell them apart.) The fitted trend comes out at **−0.06 s per lap** (median over races). That's fuel burn and the track rubbering in together, in the range expected for fuel alone.

**Only laps that show real pace.** Left out:
- laps under safety car, virtual safety car or yellow flags
- lap 1, in-laps and out-laps
- wet tyres
- laps the timing system flags as inaccurate
- spins (more than 7% off the driver's typical lap)
- **laps in traffic**: any lap finished less than 2 s behind the car ahead, on that lap or the one before

The traffic filter matters. Without it the soft tyre looks slower than it is, because softs are mostly used at the start, when cars are queued behind each other.

**Pulling noisy estimates toward typical values.** A compound used for only a handful of laps can produce wild numbers, so each race's estimates are pulled toward what is typical, more strongly when there is less data.

**The forecast for a race** starts from that track's earlier races (recent years count more), blended with a typical race. Then it's **shifted by this weekend's practice**: if Friday's long runs lost more time than the forecast expected, the race forecast moves the same way, more so when there were more runs.

## How it is tested

Everything is **walk-forward**: each race is forecast from races that happened before it (plus that weekend's practice, which happens before the race), never from the race itself or later ones. An automated test checks this. Every setting (the traffic threshold, how strongly to pull toward typical, how much to trust a track's history, how much to trust practice) was chosen on **2023** only. The numbers below are for **2024 to 2026**, which played no part in those choices. (The race replay's choices below were made on 2021-23, still before the test.) Confidence intervals resample whole races, because stints in the same race share its conditions.

**Test 1, wear:** for each stint of 8+ clean laps, how much lap time did it actually gain or lose from start to finish, and how close was the forecast? The error is scaled to a 20-lap stint so it reads in seconds.

**Test 2, strategy:** for each dry race, take the fastest one- or two-stop plan under the pre-race forecast (using that track's typical pit-lane time loss, measured from earlier races). Then score it using the wear the race actually showed, against the best plan in hindsight. A plan's time is the sum of its stints, so the order they're run in makes no difference to the model. Each plan is therefore put in the exact order top-10 finishers used most for those compounds in 2018-2023: softer tyre first, except that a race on all three goes medium, hard, soft. Two stints on the same compound go shorter first, which is only a convention.

## Findings (2024 to 2026)

### Forecasting wear

| Forecast | Error, s per 20-lap stint |
|---|---:|
| Ignore tyre wear (fuel only) | 1.48 |
| Typical race | 1.02 |
| This track's history | 0.983 |
| **+ this weekend's practice** | **0.949** |
| Hindsight: fit on the race itself (not a forecast) | 0.69 |

![Forecast error by season](docs/img/stint_forecast_error.png)

- **Modelling wear is most of the gain.** Ignoring it misses by 0.53 s more per stint (95% interval 0.39 to 0.67).
- **Practice helps, a little.** It improves the forecast in every season (2024: 0.952 → 0.915 s, 2025: 0.846 → 0.838, 2026: 1.125 → 1.072) and on every compound: 0.034 s overall (95% interval 0.007 to 0.063). About half of that is just correcting the forecasts' tendency to under-predict wear (bias −0.26 → −0.12 s): shifting the track-history forecast by 2023's median miss alone gets to 0.964 s, and practice's gain over that (0.015 s, −0.012 to 0.043) isn't distinguishable from zero.
- **Track history barely beats a typical race on 2024-26** (0.983 vs 1.02), and race by race the difference isn't distinguishable from zero. In 2023 it helped clearly (0.77 vs 0.94). Conditions on the day matter more than a track's past, which is why that weekend's practice adds something.
- **Most of what's left can't be forecast.** Stints that should behave the same (same race, same compound, tyre ages within 3 laps at both ends: 2,262 pairs) still differ by about **0.62 s** per 20 laps each, and teammates in the same car by 0.62 s. That's traffic and how each driver manages the tyres. Hindsight (0.69 s) is already close to that floor (the red line in the chart), so of the forecast's 0.949 s, only about a third is left to win with better information.
- **Softs are hardest** (1.35 s error vs 0.80 s for hards). They're raced least and in the shortest stints.
- **2026 is the worst year** (1.07 s). New cars and tyres arrived, and history from the old cars fits them less well.
- **New tracks are hard, and practice doesn't rescue them.** On the three tracks with no history (Las Vegas 2024, Madrid 2026, and the 2026 Bahrain GP that was moved to Sepang in Malaysia; 67 stints) the error is 1.39 s, and practice makes it slightly worse (1.42 s): the surface changes too much over a new track's first weekend.
- **Pirelli's compound choice adds nothing to the forecast, and that's informative.** After Pirelli's choice for each track, softer rubber doesn't wear faster across races: in the 18-inch era (2022-25) a C1 lost a median 1.49 s after 20 laps and a C5 0.83 s. Pirelli brings soft compounds to gentle tracks and hard ones to tough tracks, so "hard, medium, soft" are already balanced to behave alike at each circuit. Forecasting each compound from the same rubber's history at that track (rather than the same label) was slightly *worse*, including at the races where Pirelli changed compounds from the previous visit (9 in 2023: 0.78 → 0.80 s; 14 in 2024-26: 1.08 → 1.12 s).

### How sure is each forecast?

Every stint forecast comes with an 80% range: how much faster or slower the stint might go, built from how far off earlier seasons' forecasts were on the same compound (2024's ranges come from 2019-23's misses, 2025's from 2019-24, and so on, so no range sees its own season). It is widened for stints under 20 laps, whose trend is much noisier (a 10-lap stint's range is 1.7 times as wide as a 20-lap one's), and by a further 20% at tracks with no history. An 80% range is about 2.4 s wide for a 14-21-lap stint and 3.2 s for an 8-13-lap one, both scaled to 20 laps.

**They hold 78% of the time** (95% interval 72 to 82%), a little under 80%:
- **By season:** 77% in 2024, 80% in 2025, 77% in 2026. **By compound:** softs 74%, mediums 81%, hards 76%. Neither difference is clearly beyond chance.
- **By stint length they now hold about equally:** 76% for 8-13 laps, 80% for 14-21, 77% for 22 or more. Before ranges depended on stint length, those were 70%, 83% and 81%.
- **New tracks are where they still fail:** 63%, up from 48%, on only three tracks (67 stints).
- **Misses lean one way:** 15% of stints wear more than the range allowed for, 8% less.
- **Misses come in whole races.** Some races have every stint inside, some none, when a track wears very differently from its past.

**How the widening was chosen, and one caveat.** The stint-length rule (width grows as (20 / laps)^0.75) and the 20% for new tracks were chosen on 2021-23, where new tracks meant just five races, so the 20% is weakly supported. That version narrowed ranges for long stints as well. Scored on 2024-26, it fixed short stints (70% → 78%) but broke long ones (81% → 69%). So ranges now stop narrowing at 20 laps. That last step was made after seeing the 2024-26 result, so the 77% for long stints isn't a clean test; 2027's live forecasts will be. On a score that rewards ranges for being both narrow and right, the final version beats the old one by 4% (95% interval 3 to 5%). Learning from misses back to 2019, not 2021, was part of the change too.

### Pit strategy (63 dry races)

| | |
|---|---:|
| Pre-race plan uses the same number of stops as the model's best plan in hindsight | 83% |
| ... as the race winner | 60% |
| Best plan in hindsight uses the same number of stops as the winner | 65% |
| Time the pre-race plan loses vs the best plan in hindsight (median) | 8.2 s |
| Pre-race plans that use softs / winners that used softs | 71% / 30% |
| Pre-race plans that start on softs / winners that started on softs | 71% / 16% |

- **Number of stops: nearly as good as it gets with this approach.** The pre-race plan agrees with the winner about as often as the hindsight-best plan does (60% vs 65%). The remaining disagreement comes from things lap times don't show: track position, undercuts, safety cars.
- **Tyre choice is the weak spot.** The model uses softs in 71% of races; winners used them in 30%. In race trim, new softs, mediums and hards come out within about a tenth of a second of each other in this data, not even in the expected order, so the model rarely sees a reason to avoid softs. Teams may have reasons it can't see: some of their softs are used sets (in 2023's dry races, 48% of soft stints began on one; the model assumes a new set for every stint), drivers manage their pace to make a set last, and softs grain, overheat and fall off a cliff.
- **Using softs is usually a close call.** Where the 2024-26 plans use softs (45 of 63 races), they beat the best plan without them by a median 6.4 s over the whole race, and by under 5 s in 44% of cases. The page and the live forecasts now show both plans and the gap.
- **Race data probably flatters softs.** For the same team in the same practice session, softs lost 0.057 s a lap more than mediums (95% interval 0.030 to 0.092; 98 weekends, 2018-23). In races up to 2023 the gap was 0.005 s (−0.004 to 0.020; 57 races). Drivers nursing softs is the likely reason, though this data can't prove it. The model takes race wear at face value, and plans soft stints of about 27 laps where winners ran about 18.
- **Where the softs go is a convention, not a finding.** The model can't tell which stint should come first (see Test 2), so every plan that uses softs with one other compound starts on them. That's why its two soft percentages are the same. Winners who used softs started on them about half the time (10 of 19).
- **Safety cars.** 47 of the 63 dry races had a safety car or VSC. In those, the winner stopped twice or more 51% of the time, against 31% without one. A stop under a safety car costs about half as much, but building expected safety cars into the planning didn't change its choices (see below): the gain comes from reacting when one happens. (In 2023 the difference didn't appear, so treat it as suggestive.)

![First stop: model vs winner](docs/img/first_stop.png)

### Pit strategy by finishing position (race replay)

The test above scores plans on clean-air race time, the same lap-time model that built them, which flatters them. Teams care about finishing position. So each race is **replayed**: for every top-10 finisher of a dry race, the other 19 cars are kept exactly as they really drove (their real time at the end of every lap), and that one driver's race is re-run lap by lap with a different plan, using the wear the race actually showed and that driver's own pace.

**Overtaking.** When the replayed car catches the car ahead, it only gets past if it's quick enough. That comes from about 30,000 real laps where a car started within 1 s of the car ahead: a car 0.5 s a lap quicker got past 12% of the time on a lap, one 2 s quicker about half the time. Each track has its own difficulty, learned only from seasons before the one being tested (Monaco needs about twice the pace advantage of Bahrain or Spa). While stuck, the chance of a pass builds up lap by lap.

**Checking the replay.** Replaying each team's *real* plan puts the driver within one place of where they really finished 69% of the time (2024-26; 75% on 2023). On average it's pessimistic: those drivers really finished 5.23rd, but their teams' plans replay to 5.58 (+0.36 places, mostly in races with a safety car, where the real field bunches up and the replayed car doesn't). Letting the replayed car close up behind a safety car was tested on 2023 and made things worse (2023's bias went from −0.11 to −0.28), so it's off. So compare plans with each other inside the replay, not with the real results.

| Average finishing position, top-10 finishers (2024-26: 509 drivers, 56 dry races) | |
|---|---:|
| What these drivers really achieved | 5.23 |
| Team's real plan, replayed | 5.58 |
| Model's pre-race plan | 5.59 |
| **Model's plan + safety-car rule** | **5.32** |
| Best plan in hindsight (not a forecast) | 4.93 |

- **On position, the model's plans are level with the teams'**: no difference on average (0.00 places, 95% interval −0.33 to +0.31). The soft-tyre problem costs time on paper, but not clearly places.
- **The safety-car rule is promising, not proven.** If a safety car or VSC is already out and a stop is due within 6 laps, stop now: the stop costs about half as much. The rule only reacts to a safety car that was out on the previous lap, so a pit wall could really make the call. The window was chosen on 2021-23 (no rule: 5.49; 3 laps: 5.37; 6: 5.34; 10: 5.36; 15: 5.42; 20: 5.80). On 2024-26 it gains 0.27 places over the plain model plan (+0.09 to +0.51) and 0.27 over the teams' plans (−0.03 to +0.57). Don't lean on the first interval just clearing zero: before stint order was set on purpose, it was 0.21 (−0.01 to +0.47), and re-ordering seven of the model's pit plans was enough to move it. It changed the outcome in only 11 of 56 races, and most of the gain is in 2025-26 (2024: 5.07 → 5.00, 2025: 5.83 → 5.51, 2026: 5.93 → 5.46).
- **The replay flatters the model.** It judges every plan with the same wear model the plans came from, so the best plan in hindsight finishes 0.66 places (0.32 to 0.99) ahead of the teams here. That's the size of the home advantage. The other cars don't react, so undercuts and covering stops aren't in it, and a stop under a safety car is assumed to cost half the usual time. Every stint is also replayed as if it began on new tyres, the teams' real ones included. On 2021-23, giving the teams' stints their real tyre ages moves their replayed average from 5.35 to 5.52, The model's plans would need real tyre ages too before the two could be compared that way.

### When does pitting early work?

A driver stuck behind a rival can stop first and use fresh tyres to jump ahead: the undercut. `tyres/battles.py` finds every pair of cars running within 3 s of each other one lap before the first of them stopped, and checks who was ahead once both had stopped. It leaves out teammates, wet tyres, safety cars, drive-throughs, and fights where the second car waited more than 5 laps.

| Gap before the first stop | Car behind stops first (406) | Car in front stops first (373) | Both stop on the same lap (126) |
|---|---:|---:|---:|
| **All** | **49%** (44 to 54%) | **22%** (17 to 27%) | 17% (12 to 24%) |
| Under 1 s | 73% | 30% | 34% |
| 1 to 2 s | 51% | 20% | 14% |
| 2 to 3 s | 28% | 9% | 7% |

*How often the car behind ended up in front, 2018-26, with 95% intervals.*

The gain splits exactly into fresh tyres (the rival's laps on old tyres against the same number on new ones) and the stops themselves:

- **Fresh tyres gain about 1.1 s for each lap the rival stays out** (0.96 to 1.24). When the rival stopped on the next lap, the move worked 36% of the time; after five laps, 72%.
- **Wear sets the size of the gain.** Splitting attempts into thirds by how much slower the old tyres were than the new ones (from the race's own wear fit), the gain rises from 0.8 to 1.1 to 1.5 s a lap, and success from 41% to 47% to 56%.
- **Tracks differ by more than luck.** Moving races between tracks at random never gave differences this large in 2,000 tries. Bahrain (2.0 s a lap), Spa, Barcelona and Shanghai (1.5 s) gain most; Monza and Silverstone (0.7 s) little. Qatar is lowest (-0.1 s) but very uncertain. Most tracks have only 10 to 25 attempts.
- **The stops swing about a quarter of the results.** 42 of 191 successes needed a quicker stop than the rival's; 53 failures would have worked with equal stops.
- **The place usually lasts:** drivers who got ahead were still ahead at the flag 72% of the time.

**Limits.** Teams choose when to try this, so 49% against 22% isn't all caused by stopping early. Only fights with a quick answer count: of 1,244 early stops within 3 s, the rival answered within 5 laps in 469. The success rate depends on those cut-offs, from 25% (within 5 s, answered next lap) to 67% (within 2 s, answered within 10 laps), but the undercut beat being the second to stop in all 12 versions tried. The wear link uses the race's own fit, so it explains results and doesn't forecast them. Calling a single attempt in advance is hard: fitted on 2018-23 and scored on 158 attempts from 2024-26, the gap cuts the squared error from 0.252 to 0.225. Time penalties served at a stop aren't separated out. Every attempt is in `output/pit_battles.csv` and every number in `output/undercut.json`.

### Wet races

Not forecast. Since 2019 only 14 races had 300+ laps on intermediates, about one or two a season: too few to tune on 2023 and test on later years. One clear finding: **intermediates barely wear**. Compared with the rest of the field on the same lap, a set is only about 0.2 s slower after 30 laps. In the wet, what matters is how fast the track dries and when to switch to slicks, not tyre wear.

## What I tried to improve it

All reproducible with `python experiments.py` (results in `output/experiments.json`). Each was judged on seasons up to 2023 first (2023 alone for the forecasts; 2021-23 for the race replay); anything that helped there was then scored on 2024-2026.

| Idea | Result |
|---|---|
| **More data: the 2018 season** | Kept. Checked again after fixing its tyre labels (data to Las Vegas 2026): on 2023, forecasts 0.759 → 0.755 s and replayed finish 4.87 → 4.85. On 2024-26, forecasts 0.973 → 0.971 s; pit plans better (median time lost 9.5 → 7.6 s, stops match hindsight 82% → 84%). |
| **More data: practice and sprint long runs** (shift the forecast by this weekend's running) | **Kept.** 0.983 → 0.949 s on 2024-26, better in every season and compound, though half of it is bias correction (see Findings). |
| **More data: Pirelli's compound choices** (forecast each compound from the same rubber's history, not the same label) | No. Slightly worse everywhere, including where Pirelli changed compounds (see Findings): Pirelli balances its choices so the labels already behave consistently. |
| **Weight practice sessions differently**: FP2 race simulations and sprints count more? | No meaningful gain. The best 2023 setting drops FP3 (qualifying preparation), and on 2024-26 it changes the error by only 0.005 s (0.949 → 0.944). All sessions count equally. |
| **Track temperature**: hotter race, more wear? | No. At the same track, hotter races showed no more wear (correlation −0.02 to −0.27 by compound, 2019-2023, the wrong direction). |
| **Team or driver wear**: some cars are easier on tyres | Helped a little on 2023 (0.77 → 0.74 s), almost nothing on 2024-26 (0.983 → 0.975 s). Car-to-car differences within a race are mostly the same noise as teammate-to-teammate. |
| **Watch the race**: re-fit wear on the first 40% of the race | Worse (0.77 → 0.93 s on 2023). Early laps on heavy fuel, a green track and managed pace mislead about later stints. |
| **Plan for the race as it might go**: average over simulated races, with wear varied as much as it has year to year and safety cars as often as they've happened at each track | Looked better on 2023 in the first version, then **failed on 2024-26** (12.0 vs 13.5 s median, 14.5 vs 15.4 s mean). With 2018's tyre labels fixed it barely helps even on 2023 (4.46 → 4.36 s with safety cars only; worse with wear spread). Not adopted. |
| **Practice in the pit plans** | Shifting all compounds: no change. Using each compound's own practice running: plans pit when winners do (first stop within 0.5-2 laps of the winner's), but the lap-time model scores them much slower (mean 16-18 s). Not adopted. |
| **Only plan stints as long as teams have run them at that track** | A trade-off. Plans get closer to the winners' (same number of stops 35% → 55%, first stop 10.5 → 3.5 laps from the winner's) but score 3.8 → 6.8 s slower on lap time. |
| **Similar tracks for new circuits** | Not built: only 67 holdout stints (4%) are on tracks with no history, and 7 in 2023 to tune on, too few to do it honestly. |
| **Practice to fix the soft tyre** | No. Even with 2,121 soft long runs, plans still use softs (75-80% on 2023 when each compound uses its own practice). |
| **Make softs wear faster**, using the practice gap between softs and mediums | No. On 2021-23, adding just a quarter of the gap cut plans using softs from 52% to 15%, and plans agreed with winners on whether to use softs less often (69% → 61%). Not tried on 2024-26. |
| **Use softs only for a clear gain** (more than 3 s) | No. On 2021-23 it cut soft use from 52% to 41% and agreed with winners no more often (69%). Plans now show the close call instead. |
| **Fix 2018's tyre names** (found while building the tyre-life model) | Done. In 2018 "SOFT" was a specific compound, often the hardest of a weekend, and the actual softest tyre went unused. Each 2018 weekend is now relabelled hardest to softest. |
| **Score plans on finishing position** (race replay with overtaking, above) | Built. The model's plans finish level with the teams' (5.59 vs 5.58). |
| **Safety-car rule**: stop now if an SC/VSC is out and a stop is due within N laps | **Kept, unproven.** N = 6 chosen on 2021-23 (5.49 → 5.34). On 2024-26, 5.59 → 5.32: +0.27 places (95% interval +0.09 to +0.51), but not clearly better than the teams' plans. An earlier version that reacted to a safety car before the pit wall could know about it, chosen on 2023 alone, looked better (+0.32); that was partly hindsight. |
| **Tyre-life limits**: cap each stint at the lap by which most earlier stints on that compound at that track had been pitted (a survival model of 9,210 stints, where stints ended by the flag or a safety car count as "could have gone longer") | No. On 2021-23, capping at the 75th percentile looked better (5.49 → 5.38, nearly all from 2022), but on 2024-26 it was no help: 5.59 → 5.61 (−0.02 places, 95% interval −0.17 to +0.14). |
| **Ranges from more history** (2021-22 too, then 2019-20) | Kept, with a caveat: adding 2021-22 took 74% to 77% of stints inside the 80% range, chosen having seen the holdout. 2019-20 was added on 2022-23 results. |
| **Ranges that widen for short stints and new tracks** | **Kept**, with a caveat (see "How sure is each forecast?"). On 2024-26, 8-13-lap stints inside the range went 70% → 76%, new tracks 48% → 63%, 22+ laps 81% → 77%. |
| **Close up behind a safety car in the replay** (as the real field does) | No. It made 2023's replay more optimistic about every plan (bias −0.11 → −0.28 places) rather than more accurate. |
| **Each driver's real tyre sets**: rebuild them from practice, qualifying and sprint laps, so plans start on the sets a driver really has | Stopped before building plans. Rebuilt sets had to explain at least 85% of used soft stints in both 2021 and 2022, a rule fixed beforehand. They explained 88% and 75% (chance: 72% and 62%), and guessing "3 laps old" for every used soft was at least as accurate. |
| **Pirelli's track ratings** (abrasion, tyre stress, traction) | Not built: Pirelli publishes them as one picture per race, and the only machine-readable copy covers 2025-26, too short to test honestly. |
| **Wet races** | Not built: too few (see Wet races). |

The pattern in the last rows is the heart of the project. Whenever data pulls the plans toward what teams actually do, the lap-time model calls the result slower. The teams are seeing things clean-air lap times don't contain: which tyre sets are left, track position, undercuts, managed pace, graining, tyre cliffs. A model built only on lap times can't tell who's right, so scoring it against itself flatters it.

## What would make it better

From reviews of this project through a race strategist's and a statistician's eyes:

1. **Know which tyre sets each driver has left.** Tried, and stopped: they can't be rebuilt reliably from lap data (see the table above). It would need the remaining sets themselves, which aren't in this data.
2. **Keep the compounds in order?** In most races where the two can be compared, the fit has the medium wearing faster than the soft, which is physically backwards: over 20 laps in 34 of the 48 races with 100+ clean laps on both (Abu Dhabi 2026 was one). Forcing soft ≥ medium ≥ hard would overrule the fit in most of those races, so it needs an explanation first (softs may be driven more gently, for example), not just a constraint.
3. **Calibrate the replay before claiming wins.** Make replayed team plans match real results on average, model stops under a safety car and a VSC separately per track, and let the cars around the replayed one react (undercuts, covering stops).
4. **Tune on several seasons at once.** Choose every setting on 2021-23 together (rolling forward one season at a time), not 2023 alone, so choices rest on more than a handful of races.
5. **Better ranges at new tracks**, where they hold only 63% of the time. Too few new tracks come along (five in 2021-23) to tune this well.

## Live forecasts

`live.py` makes a forecast for each race weekend once its last practice session (FP3, or the sprint on sprint weekends) is in and before the race: each compound's expected wear with its 80% range, and the pit plan (with the best plan without softs beside it, when the plan uses them). It writes it to `forecasts/<year>/<round>-<race>.json` (for example `forecasts/2026/23-abu-dhabi-grand-prix.json`) with the UTC time it was made and never overwrites it, so the git history shows it existed before the race. After the race, `python live.py score` adds how it did and what the top 10 actually ran, and the project page shows the latest one. `.github/workflows/live.yml` runs both every 3 hours from Friday to Monday.

**How each forecast is scored, fixed in advance:** for every stint of 8+ clean laps, the miss is the actual trend minus the forecast, scaled to 20 laps. Reported per compound: the number of stints, the median miss and the median absolute miss, and the share inside the 80% range. The saved range is for a 20-lap stint; from 2027 it is widened for shorter stints by the rule above, which each forecast file records. Plus the top 10's actual stints, to compare with the pit plan. A compound with one or two clean stints says little. One difference from the tests above: live pit plans include that weekend's practice shift, while the tested pit plans use track history only.

**The first one, Abu Dhabi 2026** (made Saturday 5 December, 17:31 UTC, 19.5 hours before the start): 16 of 18 soft stints and 10 of 11 medium stints finished inside their ranges, with a typical miss of 0.61 s and 0.53 s per 20 laps. The one clean hard stint missed. The plan was one stop, soft for 29 laps then hard. Four of the top 10 stopped once, two of them around laps 31-34, but all ten used mediums, not hards.

## Run it

In PyCharm, open each file and click the green ▶ arrow:

1. `step1_setup.py`: one time, creates `.venv` and installs packages
2. `step2_run_analysis.py`: downloads the lap data (first time about 140 MB from GitHub), fits every race, runs the tests and the race replay, writes `output/` and the charts (about 7 minutes)
3. `step3_run_tests.py`: the automatic checks

Or from a terminal: `python run.py`, then `python experiments.py` to re-run the improvement tests (about 10 minutes).

## Files

| | |
|---|---|
| `tyres/data.py` | download, tidy, gap to the car ahead, clean-lap filter, practice/sprint long runs |
| `tyres/model.py` | the per-race lap-time model (fuel, compound offset, wear) |
| `tyres/forecast.py` | forecasting wear from earlier races and the weekend's practice, the stint test, forecast ranges, and the rubber-matching experiment |
| `data/compounds.csv` | Pirelli's hard / medium / soft compound for 173 races, with sources |
| `tyres/strategy.py` | pit-lane time loss, plan search, and the strategy tests |
| `tyres/replay.py` | the race replay: overtaking model, replaying a driver's race with another plan, the safety-car rule |
| `tyres/life.py` | the tyre-life survival model |
| `tyres/battles.py`, `tyres/undercut.py` | pit-stop battles: when stopping before a rival gains the place |
| `live.py`, `forecasts/` | timestamped forecasts before each race, scored after it |
| `tyres/report.py` | charts |
| `tyres/website.py` | builds the project page, `docs/index.html` |
| `tyres/experiments.py`, `experiments.py` | the improvement ideas above and the noise-floor analysis |
| `output/` | wear for every race, every long run, every stint forecast with its 80% range, every race's plans, every replayed driver (`replay_*.csv`), `summary.json`, `experiments.json` |

## Data

Lap-by-lap timing 2018-2026 for races, sprints and practice from [TracingInsights](https://github.com/TracingInsights), which archives the official F1 live-timing feed via FastF1. A few 2018-2019 sessions are incomplete in the archive and are skipped. Pirelli compound choices: `data/compounds.csv` (a source for every row; see The data). This project is unofficial and not associated with Formula 1 or Pirelli.
