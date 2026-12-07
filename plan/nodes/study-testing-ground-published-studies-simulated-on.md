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

**Model fixes after the first fresh runs (2026-12-07).** Bray 2012 and Hamano 2024 re-labelled "used to build the model"
first. Added to `lifestyle_sim`: (1) glycogen with 2.7 g water per g following carbohydrate intake (Hall 2011
appendix); weight and fat-free mass include it; (2) protein outside training: in a surplus the Forbes lean share
scales with protein between the average requirement (0.66 g/kg, WHO/FAO/UNU 2007; negative below) and ~1.6 g/kg;
in a deficit higher protein spares lean tissue (Krieger 2006). No separate correction for the surplus gain.
In-sample (all six studies are now build studies, so this is not evidence): pooled CRPS 1.06 -> 0.85 kg (20 outcomes;
7,700 kcal rule 2.66). Bray 1.41 -> 0.61, Nedeltcheva 0.68 -> 0.57, Hall 0.57 -> 0.52, Hamano 0.77 -> 0.72 (still +0.31
vs +1.1 kg in a week), CALERIE 1.27 -> 1.50 worse, Longland 1.07 -> 1.18 worse (glycogen loss in a deficit pulls lean
further from the reported gain). Planted defects on six studies (rule unchanged, pooled +10 %): 3 of 6 caught;
the new protein term's reversal is caught (+37 %; Bray +179 %); sleep (+6 %) and ultra-processed (+9.99 %) reversals
now fall under the pooled threshold although obvious in their own studies (Nedeltcheva +34 %, Hall +100 %, Hamano
+82 %); the protein-with-training term is still exercised by no study.
**Declared now, for the next suite (not applied to results already seen):** a defect also counts as caught if any
single study's mean CRPS rises by 25 % or more. The pooled rule dilutes as studies are added.

**Round 3 (2026-12-07):** study intake with traced evidence sheets (`pipeline/rehabtwin/study_intake.py`), regression
runner, coverage targets (7 of 13 terms met), per-study defect rule, noise-free comparisons. Full log:
`validation/results/study_sim/ITERATION_LOG.md`.

