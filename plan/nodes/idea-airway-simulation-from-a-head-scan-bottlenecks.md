---
type: "idea"
title: "Airway simulation from a head scan: bottlenecks, swelling, virtual surgery"
status: "new"
area: "person-model"
serves:
  - "[[pillar-simulate]]"
source: "owner 2026-12-07"
updated: "2026-12-07"
---
# Airway simulation from a head scan: bottlenecks, swelling, virtual surgery

CT/CBCT/MRI -> air-space segmentation -> OpenFOAM airflow: resistance per side, flow split, minimum cross-sections (bottlenecks), wall shear; what-ifs for mucosal swelling (allergy, nasal cycle), decongestion, septum and turbinate changes. Needs a head scan (none public with CFD found). Validation against measurement is mixed in the literature. Design and sources: docs/research-airway-simulation.md.

## Resources

- [Scoping review](https://www.mdpi.com/2077-0383/15/20/8069)

**Prototype (2026-12-07):** OpenFOAM pipeline on the Carleton standardised nasal template, verified on pipe flow;
swelling and decongestion what-ifs. Results: `validation/runs/airway/README.md`. Open: a personal scan, tongue and
throat (needs a dataset such as the USC speech MRI database), measurement to test against.

