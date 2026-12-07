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
