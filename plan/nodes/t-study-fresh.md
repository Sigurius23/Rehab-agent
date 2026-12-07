---
type: "test"
title: "Fresh studies reproduced by the twin cohorts"
status: "planned"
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

