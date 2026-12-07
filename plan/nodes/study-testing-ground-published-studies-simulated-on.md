---
type: "step"
title: "Study testing ground: published studies simulated on twin cohorts"
status: "open"
area: "nutrition"
parent: "[[pillar-adapt]]"
depends_on:
  - "[[adapt-nutrition-body-composition]]"
priority: "2"
source: "owner 2026-12-07"
updated: "2026-12-07"
---
# Study testing ground: published studies simulated on twin cohorts

A study (population, arms, duration, reported outcomes) is rebuilt as a cohort of twins and run through lifestyle_sim; each reported outcome is checked against the twins' 10-90 % band over effect-size worlds. 'apply' runs the arms on one person and flags when they are outside the study's population. Code: pipeline/rehabtwin/study_sim.py, study_report.py, specs in pipeline/studies/.

First runs (2026-12-07): 2 of 13 reported outcomes reproduced. Studies used to build the model mostly not reproduced either: Nedeltcheva 2010 total loss about half (early water and glycogen not modelled; sleep effect mid-value ~5x too weak for its own source); Hall 2019 unprocessed arm lost 0.9 kg, model 0; CALERIE CR arm -10.3 vs -7.5 kg. Longland 2016 (not used to build the model) was run WITHOUT a pre-written expected result, so it is exploratory and no longer fresh: lean -0.7 vs +1.2/+0.1 kg reported, no protein difference, fat loss too small; the 'deficit above 500 kcal/day stops lean gain' rule fails there. Fresh studies from now on need an expected result first (`t-study-fresh`).

**Upgrades after reviewing the owner's research on automated discovery (2026-12-07).** Four changes, each from a
failure mode documented there (the evaluator is the product; scores without a false-claim term grow with
vagueness; planted defects check the referee; sealed, hashed pre-registration):
- **Proper scoring.** Each outcome is scored with the CRPS of the twins' forecast (kg; charges for error and for
  vagueness). The old "CI overlaps the band" verdict rewarded wide bands and is gone; inside/outside the 10-90 %
  band is still shown.
- **Baselines.** The twin must beat "no change" and the 7,700 kcal/kg rule (a quarter as fat-free mass). Mean CRPS
  over the 13 outcomes: twin 0.92 kg, rule 3.34, no change 2.32 (CALERIE dominates the rule's error); the twin beats
  both in every study's mean but loses to the rule on some single outcomes.
- **Planted defects** (`study_sim suite`): 3 of 5 caught under the rule fixed before the run (pooled CRPS +10 %).
  Missed: reversed protein effect (+0 %: no seed study engages the protein term, every deficit switches it off) and
  reversed ultra-processed effect (+8 % pooled, +81 % on Hall 2019 alone). Some defects score *better* on single
  studies (inverted partition: Nedeltcheva -27 %, Hall -44 %), so the model is far off there. The rule is kept;
  a per-study rule would be a change made after seeing results.
- **Sealed pre-registration, enforced in code.** A fresh study runs only with `studies/prereg/<id>.json`
  (spec hash, expected results, approved_by), committed unchanged; otherwise `run` refuses, unless `--exploratory`,
  which spends the study. Every run goes to a hash-chained log (`validation/results/study_sim/runs.jsonl`,
  `study_sim verify-log`). Longland 2016 is marked seen. Every spec lists the assumptions it adds.

