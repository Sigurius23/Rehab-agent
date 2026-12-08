# Study testing ground: iteration log

Rules: development studies (`role: development`, `used_to_build_model: true`) are for finding and fixing gaps and are
never evidence. Fresh holdout studies are scored only with an owner-approved, committed pre-registration. Every
run is also in the hash-chained `runs.jsonl`. Coverage (`study_sim coverage`) uses predictions only, so it never
spends a fresh study.

## Round 1 (2026-12-07)

**Coverage before** (6 studies, `coverage0.json`, term exercised if switching it off moves a prediction >= 0.1 kg):
not exercised: training builds lean, protein x training, sleep -> muscle building, sleep -> intake.
Fixed first: common random numbers in `_draw` and a glycogen switch, so coverage is not Monte Carlo noise.

**Development studies added** (complementary to the gaps): Villareal 2017 (older adults, deficit + training,
6 months), Tasali 2022 (sleep extension, eating freely), Bouchard 1990 (84-day overfeeding; numbers FROM MEMORY,
web search limit reached, verify). Coverage after (`coverage1.json`): sleep -> intake and both training terms now
exercised; still not: protein x training, sleep -> muscle building.

**Results (CRPS kg, twin / 7,700 rule):**
- Villareal: 0.15 / 3.99. Lean -1.18 vs -1.0 and -1.98 vs -1.7: close.
- Tasali: 0.43 / 0.58. Weight effect of sleep far too small: difference -0.18 vs -0.87 kg. The intake effect
  (~130 kcal/day per hour, 1.2 h) gives ~150 kcal/day; the study measured -270 kcal/day.
- Bouchard: 0.83 / 1.07. Weight right (+8.3 vs +8.1) but split wrong: fat +4.2 vs +5.4, lean +4.1 vs +2.7.

**Gaps found, not yet fixed** (next round): (1) sleep -> intake effect too small for an extension of ~1.2 h (check
the per-hour value and the hours in the spec); (2) in a long surplus with ample protein the model puts too much into
lean tissue (Forbes partition at low body fat plus glycogen water); verify Bouchard's numbers first.
Not started: verifying memory-based numbers, a study that exercises protein x training, the fresh holdout set.

## Round 2 (2026-12-07) — run autonomously

The owner waived approval for this loop ("I would like you to do this fully autonomously without my approval").
Pre-registrations are still written and committed before each fresh run; `approved_by` records the waiver and the
result is labelled "self-approved: evidence, weaker than owner-approved".

**Verification.** Bouchard 1990 read from the paper's PDF (table 1): weight 60.3 -> 68.4 kg (+8.1, SD 2.4), fat
6.9 -> 12.3, fat-free 53.4 -> 56.1, 11.3 % fat, diet 15 % protein / 50 % carbohydrate. The memory-based numbers were
right; the spec's starting body fat (from BMI) was not, and was replaced by the measured 11.3 %. Tasali's +1.2 h
sleep difference verified (abstract). Villareal's diet details: the PMC page is behind a bot check, still flagged.
Antonio 2014 (would exercise protein x training): behind a login, not used.

**Model changes (all from development studies, labelled so):**
1. Sleep -> intake (free eating): mid 130 -> 190 kcal/day per hour (range 120-250), from its own sources (Tasali RCT
   -270 kcal for +1.2 h; meta-analysis +385). Tasali CRPS 0.43 -> 0.37; the 2-week weight effect is still too small
   (-0.27 vs -0.87 kg).
2. Surplus partition: Forbes replaced for gains by a lean fraction of weight gained, 30-50 % (mid 40 %), still cut
   by low protein. Reason: with Bouchard's measured 11 % fat, Forbes put ~60 % of the gain into lean tissue
   (+5.3 vs +2.7 kg). Calibrated on Bouchard (33 %) and Bray (47-49 %). Bouchard CRPS 1.60 -> 0.44; Bray 0.61 -> 0.43.

**Fresh holdouts** (pre-registered, self-approved, committed in 7c65643 before running):
- Hall 2015 (30 % cut from carbohydrate vs fat, 6 days, ward): expected all three outside, twin beats baselines —
  **met**. Direction right (carbohydrate cut loses less fat, through glycogen), size ~40 % of measured (-0.08 vs
  -0.22 kg). CRPS 0.08 vs rule 0.14.
- Levine 1999 (+1000 kcal/day, 8 weeks): expected outside (too high), twin beats baselines — **met**. +6.4 vs ~+4.5
  kg (press figure). CRPS 1.65 vs rule 2.77.
Both are now spent: any change made because of them makes them build studies.

**Gaps found (next round):** (1) overfeeding raises everyday movement (NEAT) far more than Hall's adaptive term
(Levine); (2) nutrient-specific fat oxidation: carbohydrate restriction raises fat oxidation but loses less body fat
— the model only gets the glycogen part; (3) sleep's weight effect over 2 weeks too small even after the intake fix
(water? expenditure?); (4) protein x training and sleep -> muscle building still exercised by no study.

## Round 3 (2026-12-07) — process, data and intake

**Intake (new, `pipeline/rehabtwin/study_intake.py`).** Europe PMC search (recorded in `pool_searches.jsonl`),
full text for open-access PMC articles else the abstract record, evidence sheets kept outside the repository
(`~/rehab-agent-data/study_evidence/`), and a trace check: every spec number must appear within 80 characters of a
context word in the source. Its false-trace rate is measured by planting wrong numbers: 0-8 % on abstracts, 13-24 %
on long full texts (Tasali, Bray); reported with every trace (`traces/`). Traces found: Bray's lean CIs (added) and
its low-protein -0.70 kg (not in the abstract: secondary); CALERIE's URL pointed to another paper (fixed); Villareal's
lean values are not in the Europe PMC record; Longland's and Levine's outcomes are untraced (secondary sources).
Fixes in the tool: Lancet middle-dot decimals, small-number tolerance, truncated sentences.

**Process.** `study_sim regress` (all non-fresh studies on the current model, compared with the previous run),
per-study catch rule for planted defects (25 %, declared before use), coverage targets (2 development + 1 holdout
per term), spent-holdout status, measurement method per outcome, source trace in every run. Regressions were noisy
(+-13 % with no relevant change) because adding an effect shifted every random draw; each effect now has its own
random stream, after which unchanged studies show exactly 0 %.

**Model, tried and rejected** (both made their target studies worse): nutrient-specific thermic effect (Westerterp
2004; Bray high-protein gain fell further from the data) and an age penalty on training gains (Morton 2018 direction;
Villareal's older adults got worse). Reverted.
**Model, kept:** a separate deficit cut-off for untrained people (beginners gain lean in a moderate deficit, review;
800-1800 kcal/day vs 350-700 trained). Noise-free regression: Villareal -29 %, 2010 DASH study -5 %, Longland -2 %,
nothing worse. Pooled CRPS 0.81 kg over 42 outcomes (7,700 rule 2.11).

**Holdouts** (fresh from the recorded search, pre-registered and committed in 1ad2979 before running, self-approved):
- protein_men_2013 (0.8 vs 1.4 g/kg, 12 weeks): **met**. Twin's protein effect far too small (difference 0.2 vs 1.1 kg).
- rt_volume_2023 (5 vs 3 sets, trained, 6 weeks at 30 kcal/kg): **not met**. Weight -5.3 vs -1.7 kg (the stated 45
  kcal/kg maintenance is probably too high); lean results inverted relative to my expectation (model: less lean
  loss with more volume; study: no difference).
- rt_weightloss_2010 (DASH +- resistance training, older): **not met**. Fat with training right (-3.9 vs -4.1); model
  cannot produce the +0.8 kg lean gain with training, and overpredicts fat loss on diet alone (-2.8 vs -0.2).
All five are now spent. Holdout record so far: 6 of 8 pre-registered expectations met (round 1: 1/2, round 2: 2/2,
round 3: 1/3; i.e. 4 of 7 studies).

**Coverage target** (`coverage3.json`): met for 7 of 13 terms. Open: sleep -> intake (no holdout), ultra-processed
-> intake (no holdout), sleep -> fat share (no holdout), protein -> lean share of a surplus (no holdout), training
builds lean (1 development study), protein x training and sleep -> muscle building (none).

**Next:** holdouts for the open terms (pool `still_needed`); the protein-sparing size (protein_men_2013); training
gains in a deficit for beginners still too small (2010 study); measurement-method differences once a study with two
methods is in.

## Round 4 (2026-12-08) — open terms: protein x training, sleep -> intake

**Search** (recorded in `pool_searches.jsonl`): Europe PMC, now restricted to randomised trials and sorted by citations
(`search --sort`), plus open-access-only queries so the numbers can be traced from full text. Europe PMC was overloaded
for part of the day (timeouts, 503).

**Process and tool fixes.**
- Intake outcome (`intake_kcal_day`, kcal/day, used as a difference between arms); pooled kg scores leave it out and it
  is summarised on its own.
- The pre-registration checker read "beats baselines" from the kg summary only, so an intake-only study always
  counted as not beating them. Found on the first such study (Nedeltcheva 2009): the run log holds two entries marked
  NOT MET; with the fixed checker the same result is MET (outcome expected outside -> outside; twin 42 kcal/day vs
  221 for both baselines). The log is append-only, so the correction is recorded here.
- The intake tool stripped abstract text between "P <" and the next ">" as if it were an HTML tag (Hartman 2007 lost
  its results); now only real tags are removed.
- `regress` handles intake-only studies; a re-check with the round-3 code showed identical numbers (Bray 0.531 both),
  and the full regression with 30 worlds is unchanged for every earlier study (0 %).

**Holdouts** (fresh, pre-registered and committed in 9be0fc3 before running, self-approved):
- Wycherley 2010 (2 x 2: standard vs high protein, with or without resistance training, ~1,500 kcal/day, 16 weeks):
  **not met** (expected 6 of 8 outcomes inside, got 2-3). The twin loses too much in the arms without training
  (CON weight -9.9 vs -8.6 kg, fat -7.5 vs -6.4) — most likely because intake was taken from food records, which
  usually under-report — and too little in HP+RT (-10.8 vs -13.8 kg weight; -9.4 vs -11.1 fat), as expected. Beats the
  7,700 rule clearly (0.91 vs 2.56 kg). Coverage shows the protein x training term barely engaged here (0.03 kg): in a
  deficit the model's training gains are mostly switched off, so this study did not test that term.
- Nedeltcheva 2009 (5.5 vs 8.5 h in bed, ad libitum, 14 days): **met** (after the checker fix). Twin +287 kcal/day
  [+236, +331] vs +221 reported: too high, as expected. The model counts no sleep above 7 h.
Holdout record: 7 of 10 pre-registered expectations met over four rounds (round 4: 1/2).

**Development:** Zdzieblik 2015 (collagen 15 g/day vs placebo, resistance training, older men with sarcopenia,
maintenance): twin +0.28 / +0.20 kg fat-free mass vs +4.22 / +2.90. Two causes: (1) my first spec ate at maintenance
without the training energy (fixed: `include_training`); (2) the model's training gain (0.5-1.5 kg per 12 weeks at a
full dose of 10 hard sets per muscle group per week, sets split evenly over the groups a session lists) gives ~0.3 kg
here. Pooled trials in older adults find ~1 kg over ~20 weeks, so this study is far above average; no model change on
one study. Logged as a gap with rt_weightloss_2010 (also too little lean gain).

**Not available:** sleep -> muscle building (no trial with weeks of sleep change and lean mass), a fresh trial for
sleep -> fat share, ultra-processed -> intake (every controlled trial found is already a model source).

**Coverage** (`coverage4.json`): still 7 of 13 terms met; sleep -> intake now has a holdout (needs a second
development study); protein x training and training builds lean each gain a development study (Zdzieblik) once
coverage is recomputed.

**Pooled** (regression, 30 worlds): CRPS 0.92 kg over 52 outcomes (7,700 rule 2.24); round 3: 0.81 over 42.

**Next:** (1) intake from food records: an under-reporting allowance for specs whose intake is self-reported (needs a
source, e.g. doubly labelled water comparisons); (2) training dose: count compound lifts toward more than one muscle
group, then re-check the training studies; (3) a maintenance-intake protein x training holdout (Mobley 2017 if its
figure values can be traced, or ten Haaf 2019 for protein alone).
