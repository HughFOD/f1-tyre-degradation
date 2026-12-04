# F1 tyre degradation

**Website: https://hughod.com/f1-tyre-degradation/** (pick a track to see its wear curves and pit plans)

**Result:** forecasting how much time a stint will lose to tyre wear, using earlier races plus that weekend's practice running, gets within **0.945 s per 20-lap stint** on 1,635 stints from 2024 to November 2026, against 1.46 s if tyre wear is ignored. A pre-race pit plan built on those forecasts picks the right number of stops in 84% of dry races (judged against the best plan in hindsight). But it costs a median 7.6 s against that best plan, mostly because it trusts the soft tyre far more than teams do. Replaying real races with track position and overtaking, the model's plans finish level with the teams' own (average finishing position 5.56 vs 5.60 for top-10 finishers). Add one simple rule, **stop early if a safety car comes out within 10 laps of a planned stop**, and they finish about **0.35 places ahead** of what the teams did (5.24). Each forecast also comes with a range, and the README checks honestly how often those ranges hold. It also explains why the plans fall short, including the ideas tested to close the gap and which ones held up.

![Tyre wear at Monza and in Hungary, 2026](docs/img/wear_monza_vs_hungary_2026.png)

*Same cars, same season. At Monza the tyres lose about half a second over 50 laps; in Hungary they lose 2-3 seconds within 30. Each dot is a clean-air lap with fuel burn and the driver's pace taken out; lines are the fitted wear curves (compounds with fewer than 150 clean laps aren't drawn). In Hungary the compounds don't wear in the expected order. That's one of the model's weak spots, covered under Findings.*

Every lap of a race, the car gets lighter as fuel burns (faster) and its tyres wear (slower). Untangling the two tells you how fast each compound degrades at each track, and from that, when to pit and on which tyres. This project measures tyre wear lap by lap in every Grand Prix since 2018, tests whether it can be forecast before a race, and tests whether those forecasts lead to good pit strategies.

## The data

Lap-by-lap timing for every race weekend from 2018 to November 2026 (lap time, tyre compound and age, stint, pit flags, track status, position, track temperature):

- **192 Grands Prix**, 212,182 laps. 88,289 of them are clean-air laps that show real pace (see below).
- **5,800 long runs** from practice (FP1-FP3) and sprint races: stretches of 5+ race-pace laps on one set of tyres, which is how teams rehearse the race on Friday. That includes 2,121 runs on softs, against only about 250 soft stints in races.
- **Pirelli's compound choice for 173 races (2019-2026)**: which rubber (C0 to C6) was the hard, medium and soft at each race, in `data/compounds.csv` with a source for every row. Most rows come from a list compiled with sources in [MisterKinn/f1-data-analyst](https://github.com/MisterKinn/f1-data-analyst/pull/127), spot-checked against seven Pirelli announcements (all matched). The two missing 2026 races (Las Vegas; the Bahrain GP relocated to Sepang) were added from Pirelli and Formula 1.

## The idea

**One equation per race.** Every clean lap is explained as:

> lap time = driver's pace that race + fuel effect × lap number + compound offset + wear(compound, tyre age)

Wear is a curve (linear plus a bend), fitted separately for soft, medium and hard. Since 2019 those labels mean the softest, middle and hardest tyre Pirelli brought that weekend. In 2018 every compound had its own name (hypersoft to superhard), so each 2018 weekend's three tyres are relabelled hardest to softest the same way.

**How fuel and wear are told apart.** Within a stint, tyre age and lap number go up together, one lap at a time, so the two effects can't be separated there. A pit stop resets tyre age while the lap count keeps going. Because drivers pit on different laps, each race contains enough of those resets to separate the two. (An automated test confirms that if every driver pitted on the same lap, the model could not tell them apart.) The fitted fuel effect comes out at **−0.06 s per lap** (median over races), which is in the physically expected range.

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

Everything is **walk-forward**: each race is forecast from races that happened before it (plus that weekend's practice, which happens before the race), never from the race itself or later ones. An automated test checks this. Every setting (the traffic threshold, how strongly to pull toward typical, how much to trust a track's history, how much to trust practice) was chosen on **2023** only. The numbers below are for **2024 to November 2026**, which played no part in those choices.

**Test 1, wear:** for each stint of 8+ clean laps, how much lap time did it actually gain or lose from start to finish, and how close was the forecast? The error is scaled to a 20-lap stint so it reads in seconds.

**Test 2, strategy:** for each dry race, take the fastest one- or two-stop plan under the pre-race forecast (using that track's typical pit-lane time loss, measured from earlier races). Then score it using the wear the race actually showed, against the best plan in hindsight.

## Findings (2024 to November 2026)

### Forecasting wear

| Forecast | Error, s per 20-lap stint |
|---|---:|
| Ignore tyre wear (fuel only) | 1.46 |
| Typical race | 1.01 |
| This track's history | 0.971 |
| **+ this weekend's practice** | **0.945** |
| Hindsight: fit on the race itself (not a forecast) | 0.68 |

![Forecast error by season](docs/img/stint_forecast_error.png)

- **Modelling wear is most of the gain.** Ignoring it misses by half a second more per stint.
- **Practice helps, a little and consistently.** It improves the forecast in every season (2024: 0.952 → 0.915 s, 2025: 0.846 → 0.838, 2026: 1.107 → 1.076) and on every compound. It also removes most of the forecast's tendency to under-predict wear (bias −0.22 → −0.10 s). Race by race the gain isn't certain yet (95% interval −0.01 to +0.04 s per race; 60% of races improve).
- **Track history barely beats a typical race on 2024-26** (0.971 vs 1.01), and race by race the difference isn't distinguishable from zero. In 2023 it helped clearly (0.77 vs 0.94). Conditions on the day matter more than a track's past, which is why that weekend's practice adds something.
- **Most of what's left can't be forecast.** Stints that should behave the same (same race, same compound, tyre ages within 3 laps at both ends: 2,063 pairs) still differ by about **0.60 s** per 20 laps each, and teammates in the same car by 0.62 s. That's how hard each driver pushes, traffic and tyre management. Hindsight (0.68 s) is already close to that floor (the red line in the chart), so of the forecast's 0.945 s, only about a third is left to win with better information.
- **Softs are hardest** (1.39 s error vs 0.80 s for hards). They're raced least and in the shortest stints.
- **2026 is the worst year** (1.08 s). New cars and tyres arrived, and history from the old cars fits them less well.
- **New tracks are hard, and practice doesn't rescue them.** On the three tracks with no history (Las Vegas 2024, Madrid 2026, and the 2026 Bahrain GP that was moved to Sepang in Malaysia; 67 stints) the error is 1.39 s, and practice makes it slightly worse (1.42 s): the surface changes too much over a new track's first weekend.
- **Pirelli's compound choice adds nothing to the forecast, and that's informative.** Softer rubber doesn't wear faster across races: in the 18-inch era (2022-25) a C1 lost a median 1.48 s after 20 laps and a C5 0.83 s. Pirelli brings soft compounds to gentle tracks and hard ones to tough tracks, so "hard, medium, soft" are already balanced to behave alike at each circuit. Forecasting each compound from the same rubber's history at that track (rather than the same label) was slightly *worse*, including at the races where Pirelli changed compounds from the previous visit (9 in 2023: 0.78 → 0.80 s; 14 in 2024-26: 1.08 → 1.12 s).

### How sure is each forecast?

Every stint forecast comes with an 80% range: how much faster or slower the stint might go, built from how far off earlier seasons' forecasts were on the same compound (2024's ranges come from 2021-23's misses, 2025's from 2021-24, and so on, so no range sees its own season). An 80% range is about 2.6 s wide over a 20-lap stint.

**They hold 77% of the time, a little under 80%:**
- **By season:** 75% in 2024, 80% in 2025, 77% in 2026.
- **By compound:** softs hold 73%, mediums 81%, hards 76%. Softs are raced least, so their earlier misses understate how wrong a soft forecast can be.

The first version built ranges from 2023 onwards only and held 74%. Forecasting 2021-22 as well, purely so the ranges have more past misses to learn from, brought that to 77%. To be upfront: this couldn't be tuned on 2023 alone (2023's ranges already held 84%), so the choice was made having seen both holdout numbers. It's the only setting in the project chosen that way. Treat them as roughly 77% ranges.

### Pit strategy (61 dry races)

| | |
|---|---:|
| Pre-race plan uses the same number of stops as the best plan in hindsight | 84% |
| ... as the race winner | 62% |
| Best plan in hindsight uses the same number of stops as the winner | 66% |
| Time the pre-race plan loses vs the best plan in hindsight (median) | 7.6 s |
| Pre-race plans that start on softs / winners that started on softs | 72% / 15% |

- **Number of stops: nearly as good as it gets with this approach.** The pre-race plan agrees with the winner about as often as the hindsight-best plan does (62% vs 66%). The remaining disagreement comes from things lap times don't show: track position, undercuts, safety cars.
- **Tyre choice is the weak spot.** The model starts most races on softs; winners almost never do. In race trim, new softs, mediums and hards come out within about a tenth of a second of each other in this data, not even in the expected order. So the model rarely sees a reason to avoid the soft's faster wear, while teams know softs also grain, overheat and fall off a cliff. Those effects show up as lost track position, not in clean-air lap times.
- **Safety cars.** 45 of the 61 dry races had a safety car or VSC. In those, the winner stopped twice or more 49% of the time, against 31% without one. A stop under a safety car costs about half as much, but building expected safety cars into the planning didn't change its choices (see below): the gain comes from reacting when one happens. (In 2023 the difference didn't appear, so treat it as suggestive.)

![First stop: model vs winner](docs/img/first_stop.png)

### Pit strategy by finishing position (race replay)

The test above scores plans on clean-air race time, the same lap-time model that built them, which flatters them. Teams care about finishing position. So each race is **replayed**: for every top-10 finisher of a dry race, the other 19 cars are kept exactly as they really drove (their real time at the end of every lap), and that one driver's race is re-run lap by lap with a different plan, using the wear the race actually showed and that driver's own pace.

**Overtaking.** When the replayed car catches the car ahead, it only gets past if it's quick enough. That comes from 29,519 real laps where a car started within 1 s of the car ahead: a car 0.5 s a lap quicker got past 12% of the time on a lap, one 2 s quicker about half the time. Each track has its own difficulty, learned only from seasons before the one being tested (Monaco needs about twice the pace advantage of Bahrain or Spa). While stuck, the chance of a pass builds up lap by lap.

**Checking the replay.** Replaying each team's *real* plan puts the driver within one place of where they really finished 69% of the time (2024-26; 75% on 2023), so the replay is roughly right, not exact.

| Average finishing position, top-10 finishers (2024-26: 491 drivers, 54 dry races) | |
|---|---:|
| Team's real plan | 5.60 |
| Model's pre-race plan | 5.56 |
| **Model's plan + safety-car rule** | **5.24** |
| Best plan in hindsight (not a forecast) | 4.96 |

- **On position, the model's plans are as good as the teams'.** The soft-tyre problem costs time on paper, but not places.
- **The safety-car rule is the real gain.** If a safety car or VSC comes out within 10 laps of a planned stop, stop then: the stop costs about half as much. The window was chosen on 2023, where the plain model plan averaged 5.22 (3 laps: 4.95, 6: 4.85, 10: 4.85, 15: 4.87; 10 was picked first and 6 ties with it on the corrected 2018 data, so it stayed at 10). On 2024-26 it beats the team's plan for 30% of drivers and loses for 20%. In every season it beats the plain model plan (2024: 5.08 → 4.95, 2025: 5.77 → 5.42, 2026: 5.97 → 5.40).
- **Caveats.** The other cars don't react to the replayed one. A stop under a safety car is assumed to cost half the usual time. And the replay uses the same wear model the plans came from, so it is still kinder to the model than to the teams. The hindsight row shows how much that matters: in this replay even perfect knowledge only gains 0.6 places.

### Wet races

Not forecast. Since 2019 only 14 races had 300+ laps on intermediates, about one or two a season: too few to tune on 2023 and test on later years. One clear finding: **intermediates barely wear**. Compared with the rest of the field on the same lap, a set is only about 0.2 s slower after 30 laps. In the wet, what matters is how fast the track dries and when to switch to slicks, not tyre wear.

## What I tried to improve it

All reproducible with `python experiments.py` (results in `output/experiments.json`). Each was judged on 2023 first; anything that helped there was then scored on 2024-2026.

| Idea | Result |
|---|---|
| **More data: the 2018 season** | Kept. Checked again after fixing its tyre labels: on 2023, forecasts 0.759 → 0.755 s and replayed finish 4.87 → 4.85. On 2024-26, forecasts 0.973 → 0.971 s; pit plans better (median time lost 9.5 → 7.6 s, stops match hindsight 82% → 84%). |
| **More data: practice and sprint long runs** (shift the forecast by this weekend's running) | **Kept.** 0.971 → 0.945 s on 2024-26, better in every season and compound. |
| **More data: Pirelli's compound choices** (forecast each compound from the same rubber's history, not the same label) | No. Slightly worse everywhere, including where Pirelli changed compounds (see Findings): Pirelli balances its choices so the labels already behave consistently. |
| **Weight practice sessions differently**: FP2 race simulations and sprints count more? | No meaningful gain. The best 2023 setting drops FP3 (qualifying preparation), and on 2024-26 it changes the error by only 0.005 s (0.945 → 0.940). All sessions count equally. |
| **Track temperature**: hotter race, more wear? | No. At the same track, hotter races showed no more wear (correlation −0.02 to −0.27 by compound, 2019-2023, the wrong direction). |
| **Team or driver wear**: some cars are easier on tyres | Helped a little on 2023 (0.77 → 0.74 s), almost nothing on 2024-26 (0.971 → 0.966 s). Car-to-car differences within a race are mostly the same noise as teammate-to-teammate. |
| **Watch the race**: re-fit wear on the first 40% of the race | Worse (0.77 → 0.93 s on 2023). Early laps on heavy fuel, a green track and managed pace mislead about later stints. |
| **Plan for the race as it might go**: average over simulated races, with wear varied as much as it has year to year and safety cars as often as they've happened at each track | Looked better on 2023 in the first version, then **failed on 2024-26** (10.6 vs 10.2 s median, 14.6 vs 14.8 s mean). With 2018's tyre labels fixed it barely helps even on 2023 (4.46 → 4.36 s with safety cars only; worse with wear spread). Not adopted. |
| **Practice in the pit plans** | Shifting all compounds: no change. Using each compound's own practice running: plans pit when winners do (first stop within 0.5-2 laps of the winner's), but the lap-time model scores them much slower (mean 16-18 s). Not adopted. |
| **Only plan stints as long as teams have run them at that track** | A trade-off. Plans get closer to the winners' (same number of stops 35% → 55%, first stop 10.5 → 3.5 laps from the winner's) but score 3.8 → 6.8 s slower on lap time. |
| **Similar tracks for new circuits** | Not built: only 67 holdout stints (4%) are on tracks with no history, and 7 in 2023 to tune on, too few to do it honestly. |
| **Practice to fix the soft tyre** | No. Even with 2,121 soft long runs, plans still start on softs (75-80% on 2023 when each compound uses its own practice). |
| **Fix 2018's tyre names** (found while building the tyre-life model) | Done. In 2018 "SOFT" was a specific compound, often the hardest of a weekend, and the actual softest tyre went unused. Each 2018 weekend is now relabelled hardest to softest. |
| **Score plans on finishing position** (race replay with overtaking, above) | Built. The model's plans finish level with the teams' (5.56 vs 5.60). |
| **Safety-car rule**: stop early if an SC/VSC comes within N laps of a planned stop | **Kept.** N = 10 chosen on 2023 (5.22 → 4.85); on 2024-26 5.56 → 5.24, ahead of the teams' 5.60. |
| **Tyre-life limits**: cap each stint at the lap by which most earlier stints on that compound at that track had been pitted (a survival model of 9,210 stints, where stints ended by the flag or a safety car count as "could have gone longer") | No. On 2023, capping at the 50th, 75th or 90th percentile gave 5.34, 5.27, 5.22 vs 5.22 without. |
| **Ranges from more history** (2021-22 too) | Kept, with a caveat: 74% → 77% of stints inside the 80% range, chosen having seen the holdout (see above). |
| **Pirelli's track ratings** (abrasion, tyre stress, traction) | Not built: Pirelli publishes them as one picture per race, and the only machine-readable copy covers 2025-26, too short to test honestly. |
| **Wet races** | Not built: too few (see Wet races). |

The pattern in the last rows is the heart of the project. Whenever data pulls the plans toward what teams actually do, the lap-time model calls the result slower. The teams are seeing things clean-air lap times don't contain: track position, undercuts, graining, tyre cliffs. A model built only on lap times can't tell who's right, so scoring it against itself flatters it.

## What would make it better

1. **Let the other cars react.** In the replay the rest of the field drives exactly as it really did, so undercuts and covering stops aren't modelled.
2. **Live forecasts** (below), from the 2026 finale on. Forecasts made and timestamped before each race are the only test that can't be accidentally tuned.
3. **Pirelli's track ratings**, if a few more seasons get collected in machine-readable form. They would help most on new tracks.

## Live forecasts

`live.py` makes a forecast for each race weekend once its last practice session (FP3, or the sprint on sprint weekends) is in and before the race: each compound's expected wear with its 80% range, and the pit plan. It writes it to `forecasts/<year>/<race>.json` with the UTC time it was made and never overwrites it, so the git history shows it existed before the race. After the race, `python live.py score` adds how far off it was. `.github/workflows/live.yml` runs both every 3 hours from Friday to Monday. The first live forecast will be the 2026 season finale in Abu Dhabi.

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
| `live.py`, `forecasts/` | timestamped forecasts before each race, scored after it |
| `tyres/report.py` | charts |
| `tyres/website.py` | builds the project page, `docs/index.html` |
| `tyres/experiments.py`, `experiments.py` | the improvement ideas above and the noise-floor analysis |
| `output/` | wear for every race, every long run, every stint forecast with its 80% range, every race's plans, every replayed driver (`replay_*.csv`), `summary.json`, `experiments.json` |

## Data

Lap-by-lap timing 2018-2026 for races, sprints and practice from [TracingInsights](https://github.com/TracingInsights), which archives the official F1 live-timing feed via FastF1. A few 2018-2019 sessions are incomplete in the archive and are skipped. Pirelli compound choices: `data/compounds.csv` (a source for every row; see The data). This project is unofficial and not associated with Formula 1 or Pirelli.
