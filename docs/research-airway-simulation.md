# Research: airway simulation from a head scan (December 2026)

Question (owner, 2026-12-07): can the twin simulate airflow through the person's airway, find bottlenecks, and show the
effect of conditions that narrow it (for example swelling from allergies)?

Short answer: yes, from a head scan (CT, cone-beam CT or MRI). Without a scan it cannot be personal: the inside of the
nose and throat is not visible on video or the body surface. Sources below were found by web search on 2026-12-07 and
read as summaries.

## What is done today

- Patient-specific nasal CFD is an established research method: segment the air space from CT, mesh it, solve the
  airflow at breathing flow rates, and report pressure drop (nasal resistance), how the flow splits between the two
  sides, where velocity and wall shear peak, and heat and moisture exchange
  ([scoping review, J Clin Med](https://www.mdpi.com/2077-0383/15/20/8069);
  [virtual septoplasty review](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12791179/);
  [standardisation framework](https://www.authorea.com/doi/full/10.22541/au.174720797.77606999/v1)).
- Virtual surgery: the same model with the turbinate reduced or the septum straightened predicts the change
  ([turbinate surgery cohort, 25 patients, CBCT](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10562334/);
  [who benefits from turbinate reduction](https://pmc.ncbi.nlm.nih.gov/articles/PMC4641847/);
  [total turbinectomy and empty nose, 2025](https://onlinelibrary.wiley.com/doi/full/10.1002/lary.31757)).
- Automation: pipelines from CT to OpenFOAM are being built for routine use
  ([automated virtual nasal surgery planning, 2025](https://www.sciencedirect.com/science/article/pii/S0167739X25002304));
  open-source proofs of concept exist ([airway3d](https://github.com/eddydong/airway3d),
  [nasal-airflow-reconstruction](https://github.com/qidiai/nasal-airflow-reconstruction)); a 2020 study used only
  3D Slicer and OpenFOAM on 16 patients ([Springer](https://link.springer.com/article/10.1007/s00405-020-06428-3)).

## How well it agrees with measurement

Mixed, and the reason is debated:
- agreement with rhinomanometry up to ~250 ml/s in a 10-person cohort, but other studies underpredict resistance by
  more than tenfold or get the direction of a surgical change wrong
  ([in-silico vs in-vivo](https://www.mdpi.com/2306-5354/11/3/239); [SINTEF](https://www.sintef.no/en/publications/publication/0198cc4eece8-e2eb9020-09e0-4b84-bbd4-1efbf654b3af/));
- a 2025 preprint traces much of the mismatch to where the rhinomanometer measures its reference pressure, not to
  the simulation ([bioRxiv](https://www.biorxiv.org/content/10.1101/2025.06.12.659340v1.full.pdf));
- wall shear and heat exchange track how open the nose *feels* better than resistance does (review; unverified).
So the first test for us should compare geometry first (cross-sectional areas against acoustic rhinometry), then
resistance with the measurement setup stated.

## Conditions that narrow the airway

- **Mucosal swelling (allergic rhinitis, colds, the nasal cycle):** I found no CFD study that models allergic swelling
  over time directly. It can be modelled as an inward offset of the lining on the turbinates and septum (millimetres),
  checked against scans taken before and after a decongestant, which several studies use.
- **Fixed narrowing:** septal deviation, enlarged turbinates, polyps, adenoids: geometry from the scan, virtual
  surgery as a what-if.
- **Throat collapse (sleep apnoea):** needs soft-tissue mechanics (fluid-structure interaction), a larger step;
  proof-of-concept only ([MDPI 2024](https://www.mdpi.com/2306-5354/13/11/1330)).

## Design for the twin (proposal)

```
head scan (CT / CBCT / MRI) -> air-space segmentation (3D Slicer or a CNN) -> watertight surface -> mesh
  -> OpenFOAM, steady laminar at rest flows (~250 ml/s), optional higher flows for exercise
  -> per side: pressure drop / resistance, flow split, minimum cross-section along the path (bottlenecks),
     velocity and wall shear maps -> 3D view and numbers in the twin
what-ifs: swelling (inward offset of the lining by region, mm), decongested, septum straightened, turbinate reduced
```
- Tier: a research visualisation, not a diagnosis. Clinical claims need a test against measurement (acoustic
  rhinometry, rhinomanometry, peak nasal inspiratory flow), pre-registered like the other tests.
- Compute: laminar steady runs take minutes to hours on this workstation; no GPU needed.
- Links in the twin: breathing (`idea-breathing`), sleep quality in the lifestyle simulation, exercise capacity.

## What is missing

- **A scan.** No public sinus CT dataset with paired segmentations and CFD was found. Options: the owner's own head
  scan (a dental cone-beam CT or a sinus CT if one exists: personal data, outside the repository), or a published
  template nasal geometry for a generic demonstration.
- **A measurement to test against** for any personal claim (acoustic rhinometry or peak nasal inspiratory flow are
  the cheapest).

## A practitioner example: Daniel Grafton / REMetrics (added 2026-12-07)

From the [JawHacks episode #104](https://jawhacks.com/episode/104-daniel-grafton) show notes (no transcript) and
[remetrics.org](https://www.remetrics.org/) (home, provider and about pages), read as summaries:
- A self-taught practitioner (upper airway resistance syndrome after nine failed soft-tissue surgeries) who runs CFD on
  **dental cone-beam CT (CBCT)**: segment the upper airway, solve in Ansys, report pressure and velocity maps, wall
  shear, streamlines, slice-by-slice pressure drop, and an obstruction severity class; before/after comparisons
  (e.g. a jaw expansion: peak airspeed 3.6 -> 2.7 m/s, single case, location and flow not stated).
- Points worth copying: **head and tongue posture during the scan changes the airway** and can corrupt the result;
  a single number such as nasal aperture area misleads; over-opening the nose risks empty nose syndrome (heat and
  moisture exchange matter, not only resistance).
- Not given: segmentation method, mesh, boundary conditions, flow rates, or any validation data; the site states its
  models are informational only, not FDA-approved, not for diagnosis. Its research and case-study posts were not read.
- For us: confirms CBCT as the practical, often already-available scan (dental), and sleep-disordered breathing as the
  main use; it does not change the validation gap above.

## Prototype on the generic template (2026-12-07)

Built in `validation/runs/airway/` (OpenFOAM 2412 from conda-forge, steady laminar) on the Carleton standardised nasal
cavity (CC-BY 4.0). Verified on pipe flow (1 %) and a mesh check (1.3 %). One side at 15 L/min: 17.6 Pa (resistance
0.07 Pa per ml/s), most of it lost at the nasal valve; lining swollen 0.5 mm in the cavity: 32.5 Pa (x1.85);
decongested 0.5 mm: 13.9 Pa (x0.79); ~1 mm swelling nearly closes the side passages (under-resolved). Results table
and limits: `validation/runs/airway/README.md`; figure `docs/figures/airway_template.png`.
Next for tongue position: the USC 75-speaker speech MRI database (3D vocal-tract scans at many tongue positions; one
subject's files 7.4 GB, all 3D scans 92.6 GB; licence stated as CC BY in the paper, none listed on figshare).

## Tongue position: one subject from the USC speech MRI (2026-12-08)

One subject (sub001), six postures, each scanned twice: quiet breathing, /i/ (tongue high and forward), /u/ (high and
back), /a/ (low and back), teeth clenched, breath held. 1.25 mm voxels, supine. The pharynx behind the tongue was
traced slice by slice (`seg_pharynx.py`); details and numbers in `validation/runs/airway/README.md`.

- **Volume is repeatable and moves with tongue position:** breathing 4.9/4.8 ml (scan/repeat), /i/ 5.6/5.5,
  /u/ 5.3/6.1, /a/ 4.5/4.5, clenched 4.6/4.2, held 3.7/4.4. A low, back tongue (/a/) narrows the throat; a high one
  widens it behind the tongue. Holding the breath and clenching vary more between repeats.
- **The single narrowest section is not repeatable** (e.g. /i/ 3 vs 8 mm²): at 1.25 mm it is one or two voxels.
- **Pressure drop cannot be read from these scans.** The lumen behind the epiglottis is a 2-3 mm slit, about two
  voxels across; the voxel staircase adds losses, and smoothing it changes the answer more than any posture would
  (breathing at 3 L/min: 34, 19 and 13 Pa for no, light and stronger smoothing, never settling). Published pharyngeal
  CFD uses CT or MRI at 0.5-0.8 mm. For a person's twin, airflow numbers need such a scan; a speech MRI supports
  volume and area comparisons only.
- Two mistakes found and fixed on the way: a size cap in the tracing cut every normal section to its dark core
  (volumes were ~40 % low), and the first flow run reported 3.1 kPa from a solver state that did not conserve mass;
  every run now records its continuity error and is marked unreliable when it fails.

## Nose to throat on a public CT (NasalSeg P004, 2026-12-08)

The speech MRI was too coarse for flow, so the next geometry is a public head CT with expert labels (NasalSeg,
130 people, 0.59 x 0.59 x 1.5 mm, CC BY 4.0). Person P004, nostrils to the lower scan edge (41.5 ml): pressure drop
9.5 Pa at 15 L/min on 1.57 M cells, passing the mass-conservation and settling checks. For comparison the
one-sided Carleton template gave 17.4 Pa; the two are not like for like (one side vs both, template vs person).
Running the same case on 4 and 8 MPI processes gave the same pressure drop within 0.4 % in 25 and 19 minutes
instead of 83. A batch over all 130 people would take about 1.7 core-hours per person at 4 processes,
roughly 55 hours one case at a time. Numbers and corrections: `validation/runs/airway/README.md`.
