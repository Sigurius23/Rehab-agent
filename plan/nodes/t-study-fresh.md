---
type: "test"
title: "Fresh studies reproduced by the twin cohorts"
status: "mixed"
expected: "Per study, in pipeline/studies/prereg/ (approved by the owner 2026-12-07 before the run). Hamano 2024: the 1-week weight difference outside the twins' band; twin beats both baselines. Bray 2012: weight inside the band for 15 % and 25 % protein, outside for 5 %; all three lean changes outside; twin does not beat both baselines"
result: "Mixed (2026-12-07). Hamano 2024 met: twin +0.26 kg [0.17, 0.40] vs reported +1.1 [0.2, 2.0], CRPS 0.77 vs 1.10 for both baselines. Bray 2012 not met (4 of 6 outcome expectations right): twin weight gain about +5.3 kg in every arm [4.9, 5.9], below 15 % (+6.05) and 25 % (+6.51), so those two fell outside instead of inside; the twin beat the 7,700 kcal rule narrowly (CRPS 1.41 vs 1.47) instead of not. The model gains the same in every arm, including +1.9 kg lean on 5 % protein where people lost 0.7 kg: it has no protein effect without training"
fresh: "yes"
record: "validation/results/study_sim/runs.jsonl"
area: "nutrition"
parent: "[[study-testing-ground-published-studies-simulated-on]]"
source: "owner 2026-12-07"
updated: "2026-12-07"
---
# Fresh studies reproduced by the twin cohorts

Choose 3 or more studies that were not used to build the model and have not been run. Before running, write per reported outcome whether its 95 % CI should overlap the twins' 10-90 % band, and get the owner's approval.

Mechanism (2026-12-07): the pre-registration is `pipeline/studies/prereg/<id>.json` with the spec's sha256, the expected
result per outcome (inside or outside the band) and whether the twin beats both baselines, and `approved_by`;
`study_sim run` checks it and reports "expected result met / not met". Before choosing studies: the set must engage
the protein and ultra-processed terms, which the current seed studies do not (planted-defect suite).

**Proposed (2026-12-07, drafts awaiting the owner's approval; nothing run).** Specs in `pipeline/studies/`, draft
pre-registrations in `pipeline/studies/prereg/` with `approved_by` empty (the run refuses until filled and committed):
- `hamano2024_upf` (Diabetes Obes Metab 2024; 9 men, 1 week each, ultra-processed vs not, eaten freely; +1.1 kg
  [0.2, 2.0]). Exercises the ultra-processed term. Expected: outside the band (model has no water/glycogen and a
  smaller effect); twin beats both baselines.
- `bray2012_protein` (JAMA 2012; 25 adults overfed 40 % for 8 weeks with 5, 15 or 25 % protein; weight +3.2/+6.1/+6.5
  kg with CIs, lean -0.7/+2.9/+3.2). Exercises protein outside a deficit. Expected: weight inside for 15 % and 25 %,
  outside for 5 %; all three lean results outside; twin does not beat both baselines.
- Considered, not proposed: Hevia-Larraín 2021 (vegan vs omnivore, 12 weeks training, leg lean +1.2 kg both): it
  reports leg lean mass, which the simulator does not output; it needs a regional lean output first.
Two studies are not enough to tell model versions apart (the owner's power tables: dozens of discordant outcomes);
this is a first fresh check, not a validation.

**Run (2026-12-07), after the owner's approval was committed (8fbf338).** Hamano met; Bray not met. What the misses
say about the model, not fixed: (1) no protein effect outside training: a low-protein surplus should store more as
fat and lose lean tissue, and protein raised resting expenditure in Bray (more weight on higher protein despite
that); (2) the twins underpredict weight gain in a surplus by ~1 kg over 8 weeks; (3) no water and glycogen, which
dominate one-week changes (Hamano). Two fresh studies spent; any model change made because of them makes them
not fresh for the changed model.

**Round 2 holdouts (2026-12-07, self-approved under the owner's waiver for this loop):** Hall 2015 (carbohydrate vs fat
cut) and Levine 1999 (overfeeding): both expected results met, including the predicted misses. Log:
`validation/results/study_sim/ITERATION_LOG.md`.

**Round 3 holdouts (2026-12-07, self-approved):** protein_men_2013 met; rt_volume_2023 and rt_weightloss_2010 not
met. Per study, 4 of 7 pre-registered expectations met so far. Log and details:
`validation/results/study_sim/ITERATION_LOG.md`.

