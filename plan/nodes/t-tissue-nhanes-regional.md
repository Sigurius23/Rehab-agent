---
type: "test"
title: "Regional fat from body circumferences: trained on NHANES DXA, tested on HIT's MRI"
status: "planned"
area: "person-model"
parent: "[[tissue-animation]]"
expected: "Proposal: on NHANES's held-out half the circumference model matches Lee 2017 and adds >= 0.15 R2 over height and weight for the trunk share of fat; on all 398 HIT MRI subjects, with circumferences measured on their SMPL bodies, leg and trunk fat reach r >= 0.75 per sex, and the trunk share reaches r >= 0.5 and beats height and weight by >= 0.15 per sex"
source: "owner 2026-12-05"
updated: "2026-12-05"
---
# Regional fat from body circumferences: trained on NHANES DXA, tested on HIT's MRI

**Proposed 2026-12-05; needs the owner's approval before anything is scored.**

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
  circumference). Adults 20–69, not pregnant, a valid scan that was not imputed (first implicate, as in
  `adapters/nhanes_strength.py`), all four circumferences present. One random half (fixed seed, split by participant)
  trains; the other half is held out for check 1.
- **Check 3:** all 398 HIT subjects (157 men, 241 women; official release `hit_dataset_v1.0.zip`, the owner's copy,
  Max Planck licence). The NHANES models never see them, so the whole cohort is test data. Local only; aggregates
  only in the repository.
- **Not usable:** the Mendeley "100 3D Body Scans" set is a spreadsheet of scanner measurements of 100 women, with
  no meshes and no tape measurements, so it cannot test avatar circumferences against a tape.

**Models (sex-specific ordinary least squares, no age or ethnicity, because HIT has neither):**
- **HW:** height and weight.
- **CIRC:** height, weight, waist, thigh, calf and arm circumference.
- Targets, each its own model: leg fat, trunk fat, leg lean and trunk lean mass (kg, DXA lean without bone), and the
  **trunk share** = trunk fat / (trunk + leg fat), in percent.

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
0.9 kg/L, lean = lean-tissue volume × 1.06 kg/L, all labelled voxels counted. DXA's region cuts and tissue
definitions differ from these, which is a further reason bias is not judged.

**Expected result (judged):**
1. **The model is sound on NHANES (held-out half):**
   a. a replication of Lee 2017's practical equation (age, ethnicity, height, weight, waist) gives total fat mass R²
      within 0.03 of 0.90 (men) and 0.93 (women);
   b. **CIRC adds to HW** for the trunk share of fat: R² higher by ≥ 0.15 per sex, and CIRC's trunk-share R² ≥ 0.35.
2. **The avatar's circumferences are plausible (reported, not judged):** on the HIT bodies, each SMPL circumference
   against the value HW-on-NHANES expects for that sex, height and weight: mean offset and r. No correction is
   fitted from this.
3. **It carries over to MRI (all 398 HIT subjects, per sex):**
   a. CIRC predicts leg fat and trunk fat with Pearson r ≥ 0.75;
   b. **where the fat sits:** CIRC's trunk share reaches r ≥ 0.5 **and** beats HW's by ≥ 0.15.
   Bias (predicted − MRI) and the lean-mass results are reported beside them, not judged.

- **My prediction:** 1a and 3a pass. 1b and 3b are the real question; I expect them to pass for women and to be
  borderline for men, whose fat distribution varies less between legs and trunk.
- **If 3b fails while 1b passes,** the loss is in the transfer (avatar circumferences or population), not in the idea;
  check 2 then says which circumference is off.
- 95 % confidence intervals (Fisher z) are reported for every r; with 157 and 241 subjects they are about ±0.07–0.10.
- **Before approval:** code may run on NHANES's training half (fitting only) and on 3 HIT subjects to check the
  circumferences; no held-out or MRI comparison is computed.
