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

