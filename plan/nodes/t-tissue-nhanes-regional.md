---
type: "test"
title: "Regional fat from body circumferences: trained on NHANES DXA, tested on HIT's MRI"
status: "failed"
area: "person-model"
parent: "[[tissue-animation]]"
expected: "Proposal: on NHANES's held-out half the circumference model matches Lee 2017 and adds >= 0.15 R2 over height and weight for the trunk share of fat; on all 398 HIT MRI subjects, with circumferences measured on their SMPL bodies, leg and trunk fat reach r >= 0.75 per sex, and the trunk share reaches r >= 0.5 and beats height and weight by >= 0.15 per sex"
result: "Not met (2026-12-05): checks 1 and 3a pass (NHANES: circumferences raise trunk-share R2 0.20 -> 0.51 men, 0.22 -> 0.65 women; MRI: leg and trunk fat r 0.86-0.97); 3b fails (MRI trunk share: men gain +0.00 [-0.04, 0.05], women +0.10 [0.06, 0.13], below 0.15). Check 2: SMPL circumferences follow height and weight (r 0.99), with a quarter of real people's spread, so the avatar cannot stand in for a tape"
fresh: "no"
record: "validation/results/tissue_nhanes_hit.json"
source: "owner 2026-12-05"
updated: "2026-12-05"
---
# Regional fat from body circumferences: trained on NHANES DXA, tested on HIT's MRI

**Proposed 2026-12-05 and revised twice the same day (data and best-practice search; then a review of the design).
The expected result above was approved by the owner on 2026-12-05, as written (commit 25767d8), before the run.**

**Question.** `t-tissue-hit-mri` showed that HIT's fat follows sex, height and mass and barely varies between people.
Can a few body circumferences, which a 3D avatar can supply, predict **where** a person's fat sits? And does a model
trained on one population (US, DXA, tape measure) carry over to another (German MRI cohort, circumferences measured
on SMPL bodies)? Fenland's regional equations kept the ranking between people in UK Biobank but lost the absolute
values (bias over 10 % for leg and visceral fat), so ranking is judged here and bias only reported.

**Precedents (read 2026-12-05).**
- Lee et al., *Br J Nutr* 2017 (NHANES 1999–2006): age, race, height, weight and waist predict DXA total fat mass
  (R² 0.90 men, 0.93 women) and lean mass (0.91, 0.85). Total body only.
- Fenland (medRxiv 2020): regional equations from anthropometry plus segmental impedance; ranking held in UK Biobank,
  absolute regional values did not.
- Fenland 3D shape (npj Digit Med 2024): SMPL shape added to height and weight raised regional R² by 0.07–0.12;
  waist and hip alone gave most of that.

**Data.**
- **Training and check 1:** NHANES 1999–2006 (CDC, public domain): DXA whole-body by region (arms, legs, trunk;
  android and gynoid from 2003) and body measures (height, weight, waist, thigh, maximal calf and mid-upper-arm
  circumference). Adults 20–69, not pregnant, all four circumferences present.
  - **No pooling across DXA eras.** CIRC is fitted on 1999–2006 only, the only years with all four circumferences;
    CIRC-WH on 2017–2018 only. Within 1999–2006 the scanner is one model (Hologic QDR-4500A) with software 12.1
    (1999–2004) and 12.4 (2005–2006); held-out performance is reported **per two-year cycle** as well as overall.
  - **Imputed scans are kept apart from observed ones.** NCHS released 1999–2006 DXA multiply imputed (five implicates).
    For **training**, the models are fitted on each implicate and averaged, so the people with imputed scans are not
    dropped (dropping them would drop some groups, for example heavier people, more than others). For **judging**,
    held-out metrics use only participants whose scan was observed (not imputed); the same metrics over all
    participants, averaged over implicates, are reported beside them. The share of imputed scans is reported.
  - One random half (fixed seed, split by participant) trains; the other half is held out for check 1.
  Fits are unweighted (prediction, not population estimates); the survey weights are only used to report the
  training sample's make-up.
- **Secondary model, reported only:** NHANES 2017–2018 has waist **and hip** next to DXA (legs, trunk, android,
  gynoid, visceral). A waist + hip model (**CIRC-WH**) is fitted there the same way, because Fenland found waist and hip
  carry most of what shape adds. 2017–2018 DXA uses the same 5 %-of-lean-to-fat correction as 1999–2006.
- **Check 3:** all 398 HIT subjects (157 men, 241 women; official release `hit_dataset_v1.0.zip`, the owner's copy,
  Max Planck licence). The NHANES models never see them, so the whole cohort is test data. Local only; aggregates
  only in the repository.
- **Reported only (check 4):** Zenodo 7108758 (CC-BY 4.0; *Eur J Clin Nutr* 2023): 242 German adults with 3D
  laser-scanner girths (waist, hip, thigh, calf, upper arm) and **bioimpedance** whole-body fat. CIRC applied to the
  scanner girths, against BIA fat %: a check on scanner girths in place of tape, with a weaker reference.
- **Not usable:** the Mendeley "100 3D Body Scans" set is a spreadsheet of scanner measurements of 100 women, with
  no meshes and no tape measurements, so it cannot test avatar circumferences against a tape.

**Models (sex-specific ordinary least squares, no age or ethnicity, because HIT has neither):**
- **HW:** height and weight.
- **CIRC:** height, weight, waist, thigh, calf and arm circumference.
- Targets, each its own model: leg fat, trunk fat, leg lean and trunk lean mass (kg, DXA lean without bone), and the
  **trunk share** = trunk fat / (trunk + leg fat), in percent.

**In use, the circumferences come from a tape** (`docs/tape-measurements.md`, NHANES's protocol). HIT has no tape
measurements, so here they are measured on each subject's SMPL body fitted to the MRI: a stand-in for tape, whose
own offsets check 2 reports.

**Circumferences on an SMPL body** (`circumferences.py`, written and checked on synthetic shapes before the run):
the standing (zero-pose) body of the subject's sex and shape parameters, cut by planes, with the perimeter of the
convex hull of each cut (a tape bridges hollows):
- **waist:** horizontal cut of the trunk at 60 % of the way from the mean hip joint to the spine joint above it
  (SMPL joints 0 and 3). This approximates NHANES's site just above the iliac crest; the SMPL joints are not anatomical
  landmarks, so this is a protocol, not a match.
- **thigh:** cut of the right leg perpendicular to it, halfway between hip and knee joint;
- **calf:** the largest perimeter of the right shank between knee and ankle joint, in 5 mm steps;
- **arm:** cut of the right upper arm perpendicular to it, halfway between shoulder and elbow joint.
- Height is the standing body's height; weight is its volume × 1000 kg/m³ (the repository's convention).

**MRI truth (check 3)** uses the regions of `t-tissue-hit-mri` (legs below the mean hip-joint level, trunk from there
to the mean shoulder-joint level, from the subject's fitted SMPL joints). Fat = (subcutaneous + visceral) volume ×
0.9 kg/L, lean = lean-tissue volume × 1.06 kg/L, all labelled voxels counted.
- **How the regions differ from DXA's.** Hologic's whole-body analysis separates the legs from the trunk with oblique
  lines through the femoral necks, and the trunk from the arms with lines through the shoulder joints; its head region
  ends under the chin. The MRI regions use horizontal planes at the hip- and shoulder-joint levels instead, so the
  groin and the lower buttocks fall differently, and the MRI trunk also stops below the neck. DXA "fat" is all fat in
  the region; the MRI fat here is subcutaneous + visceral (intermuscular fat is in HIT's lean label).
- **Sensitivity, reported:** the leg/trunk boundary moved 5 cm up and 5 cm down along the body axis; if 3b's verdict
  changes within that range, the result says the verdict depends on the region definition.
- These differences mostly shift absolute values, which is why ranking is judged and bias only reported.

- Not fresh: 40 of the 398 HIT subjects (the test split) were scored in [[t-tissue-hit-mri]]; nothing from that test fed into these models or sites. NHANES's held-out half was unseen.

**HIT is not used to tune anything.** Every modelling choice (predictors, targets, model form, measurement sites,
region boundaries) is fixed above, on NHANES and on paper. HIT's MRI and its subjects' bodies are used once, for
scoring, after approval.

**Expected result (judged):**
1. **The model is sound on NHANES (held-out half):**
   a. a replication of Lee 2017's practical equation (age, ethnicity, height, weight, waist) gives total fat mass R²
      within 0.03 of 0.90 (men) and 0.93 (women);
   b. **CIRC adds to HW** for the trunk share of fat: R² higher by ≥ 0.15 per sex, with the 95 % bootstrap interval of
      that gain (2000 resamples of held-out participants, paired) above zero, and CIRC's trunk-share R² ≥ 0.35.
2. **The avatar's circumferences are plausible (reported, not judged):** on the HIT bodies, each SMPL circumference
   against the value HW-on-NHANES expects for that sex, height and weight: mean offset and r. No correction is
   fitted from this.
3. **It carries over to MRI (all 398 HIT subjects, per sex):**
   a. CIRC predicts leg fat and trunk fat with Pearson r ≥ 0.75;
   b. **where the fat sits, the main comparison:** CIRC's trunk share reaches r ≥ 0.5 **and** beats HW's r by ≥ 0.15,
      with the 95 % paired bootstrap interval of the gain (2000 resamples of subjects) above zero.
   Reported beside them, not judged: the spread of the predictions against the MRI's (SD ratio; HIT's was 0.15–0.3,
   a warning sign rather than a threshold fixed in advance), calibration slope and calibration-in-the-large (MRI
   regressed on prediction), Bland–Altman bias and limits, the lean-mass results, and the boundary sensitivity below.
4. **Reported only:** CIRC-WH on NHANES 2017–2018's held-out half and on HIT (hip measured on SMPL like the waist);
   CIRC on the Zenodo scanner girths against BIA fat %.

- **My prediction:** 1a and 3a pass. 1b and 3b are the real question; I expect them to pass for women and to be
  borderline for men, whose fat distribution varies less between legs and trunk.
- **If 3b fails while 1b passes,** the loss is in the transfer (avatar circumferences or population), not in the idea;
  check 2 then says which circumference is off.
- 95 % confidence intervals (Fisher z) are reported for every r; with 157 and 241 subjects they are about ±0.07–0.10.
- **Reporting:** the result follows TRIPOD+AI (Collins et al., *BMJ* 2024;385:e078378) for model development and
  external validation: data sources, participants, predictors and their measurement, sample size, missing data,
  performance including calibration, and limitations.

**Best practice this plan follows, and where it falls short (search of 2026-12-05).**
- External validation in a different population, ranking and calibration reported separately: done (HIT, Zenodo).
  Published body-composition equations often lose accuracy in a new population and need recalibration; no
  recalibration is fitted here, so the transfer is seen as it is.
- Calibration slope and intercept, not only r (TRIPOD+AI; Riley et al., *BMJ* 2024;384:e074821, which shows 100
  subjects are too few for stable calibration): 157 and 241 subjects are enough for ranking, borderline for
  calibration, so calibration is reported, not judged.
- **Scanner or avatar circumferences against a tape: not met.** ISO 20685-1 asks for a validation of scanner against
  manual measurements in at least 40 people, and published scanners differ from tape by up to 5–6 cm at hip and
  thigh while agreeing at the waist. No open dataset pairs body meshes with tape measurements, so check 2 can only
  show offsets against NHANES's expectations, not prove the avatar measures like a tape. Closing this needs data
  collection (tape plus phone capture on 40 or more people), which is the owner's decision.
- Measurement sites follow NHANES's protocol as closely as SMPL joints allow; the site definitions are written down
  before the run (above).

**More data, not used here (each needs an application or registration by the owner):** KNHANES 2008–2011 (Korea;
DXA with waist; public microdata after registration), Shape Up! Adults and Kids (3D scans with DXA; by request to the
authors), MrOS and Health ABC (older adults; DXA, waist and hip; NIA Aging Research Biobank), UK Biobank (MRI, DXA,
body measures; approved researchers), the Pennington 3D-scan cohort (raw data offered by the authors).
- **Before approval:** code may run on NHANES's training half (fitting only) and measure circumferences on synthetic
  SMPL bodies (random shape parameters) to check the geometry. No HIT subject, no held-out NHANES data and no MRI
  is touched.

**Result (2026-12-05): the expected result is not met. Checks 1 and 3a pass; 3b fails.**
Figures: `validation/results/tissue_nhanes_models.json` (models and NHANES checks), `tissue_nhanes_hit.json` (HIT,
aggregates only), `tissue_nhanes_posthoc_50betas.json`; scripts: `validation/runs/tissue_hit/` (`nhanes_regional.py`,
`circumferences.py` frozen in 913b957 before any HIT subject was measured, `score_nhanes_hit.py`).
- **One fix before any judged number:** SAS transport files store zero as about 5e-79, so the first run counted every
  scan as imputed and produced no held-out numbers. The flags are now rounded (913b957).

**Check 1, NHANES held-out half, observed scans only (2,820 men, 2,582 women; 17 % / 20 % of participants had
imputed scans): pass.**

| | Men HW → CIRC (R²) | Women HW → CIRC (R²) |
|---|---|---|
| Lee replication, total fat (target 0.90 / 0.93 ± 0.03) | 0.898 | 0.941 |
| leg fat | 0.67 → 0.72 | 0.73 → 0.84 |
| trunk fat | 0.79 → 0.90 | 0.88 → 0.93 |
| leg lean | 0.70 → 0.84 | 0.77 → 0.82 |
| trunk lean | 0.84 → 0.85 | 0.80 → 0.82 |
| **trunk share** | **0.20 → 0.51**, gain +0.30 [0.28, 0.33] | **0.22 → 0.65**, gain +0.43 [0.40, 0.45] |

Per cycle (trunk share, CIRC): men 0.48–0.52, women 0.58–0.71 across the four cycles. Over all participants, averaged
over implicates: 0.48 / 0.59.

**Check 2, SMPL circumferences on the HIT bodies (reported).** Each correlates r 0.98–1.00 with what NHANES expects
from that sex, height and weight. The spread beyond height and weight is 0.4–1.5 cm (men) and 0.6–1.5 cm (women),
against 1.8–5.4 cm and 1.9–6.2 cm in NHANES. Mean offsets: within 2 cm except women's waist (+6.8 cm; the SMPL site
sits higher or the body is fuller there than NHANES's iliac-crest site).

**Check 3, all 398 HIT subjects (157 men, 241 women), planned boundary.**

| | Men: HW r | CIRC r [95 % CI] | Women: HW r | CIRC r [95 % CI] |
|---|---|---|---|---|
| leg fat | 0.86 | 0.86 [0.82, 0.90] | 0.92 | 0.93 [0.91, 0.95] |
| trunk fat | 0.96 | 0.96 [0.94, 0.97] | 0.97 | 0.97 [0.96, 0.98] |
| leg lean | 0.74 | 0.74 | 0.82 | 0.82 |
| trunk lean | 0.87 | 0.87 | 0.89 | 0.89 |
| **trunk share** | 0.69 | 0.70 [0.60, 0.77] | 0.68 | **0.78** [0.73, 0.83] |
| trunk-share gain CIRC − HW | | **+0.004** [−0.04, 0.05] | | **+0.10** [0.06, 0.13] |

| # | Expected | Result |
|---|---|---|
| 1a | Lee replication within 0.03 | **Pass** (0.898 / 0.941) |
| 1b | trunk-share gain ≥ 0.15 with interval > 0, CIRC R² ≥ 0.35 | **Pass** (+0.30 / +0.43; 0.51 / 0.65) |
| 3a | leg and trunk fat r ≥ 0.75 per sex | **Pass** (0.86–0.97) |
| 3b | trunk share r ≥ 0.5 and gain ≥ 0.15, interval > 0 | **Fail:** men no gain; women a real gain (+0.10) but below 0.15 |

- **Boundary sensitivity:** with the leg/trunk boundary 5 cm down or up, men's gain stays at −0.00 / +0.01 and
  women's at +0.08 / +0.11; 3b's verdict does not depend on the region definition.
- **Reported:** predicted trunk share is squeezed towards the average (SD ratio 0.33 men, 0.46 women; calibration
  slope 2.1 / 1.7), and regional fat less so (0.60–0.72). Lean is overestimated by 2–6 kg per region (DXA lean
  includes what MRI labels differently). The waist + hip model (2017–2018) reaches trunk share r 0.73 / 0.80 on HIT.
  Zenodo (scanner girths, BIA reference): CIRC's fat % r 0.84 / 0.78 against HW's 0.67 / 0.75.
- **A surprise:** height and weight alone predict the MRI trunk share far better in HIT (r 0.68–0.69) than in NHANES
  (R² 0.20, r ≈ 0.45). Part of the reason may be the region definitions; it is not resolved here.

**What it means.**
- **Tape measurements carry where the fat sits, in NHANES.** That part holds clearly.
- **The avatar cannot stand in for the tape.** SMPL bodies fitted to these MRIs vary in girth only with overall size;
  the individual shape a tape picks up is not in them. So check 3 tests avatar circumferences, which carry almost no
  information, and cannot tell whether real tape measurements would carry over to MRI. Women keep a real gain even so.
- **This supports the plan change of 2026-12-05:** tape as the input, the avatar for display. What is still untested is
  tape measurements against an MRI or DXA cohort other than NHANES; that needs such data (Shape Up!, KNHANES, UK
  Biobank, or own measurements).

**Post hoc (written after the result): all 50 fitted shape parameters instead of 10.**
`posthoc_nhanes_50betas.py`, `validation/results/tissue_nhanes_posthoc_50betas.json`. The spread beyond height and
weight stays at 0.4–1.6 cm (men) and 0.5–1.8 cm (women); the trunk-share gain stays at +0.01 [−0.03, 0.05] (men) and
+0.11 [0.08, 0.15] (women). The missing variation is not in the extra parameters either.
