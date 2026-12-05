---
type: "test"
title: "Fat from body shape against MRI, and its consistency across videos"
status: "running"
area: "person-model"
parent: "[[tissue-animation]]"
expected: "Proposal: with the person's own body shape HIT's subcutaneous-fat fraction tracks MRI (r >= 0.80 per sex, MAE <= 5 points); from sex, height and mass alone r >= 0.60 and MAE <= 6, better than the sex average; the trunk-vs-legs split follows MRI with the own shape (r >= 0.5) but not from height and mass alone (r < 0.5); on LabValidation the same person's videos agree within 1 point (ICC >= 0.9)"
source: "owner 2026-12-05"
updated: "2026-12-05"
---
# Fat from body shape against MRI, and its consistency across videos

The expected result above was approved by the owner on 2026-12-05, as written, before the run.

**Question.** How much of a person's fat distribution can this pipeline know? A training video gives at best the
body's outer shape, and in practice one camera's shape is weak (HSMR's shapes sit close to average), so the inputs
that really carry information are sex, height and mass. MRI is the reference; there is none for the LabValidation
subjects, so on them only consistency can be tested.

**Data.**
- **Accuracy:** the HIT dataset's test split (Hugging Face `varora/HIT`, Max Planck licence): 15 men and 25 women
  HIT was not trained on. Each has a whole-body MRI segmented into lean tissue, subcutaneous fat (AT), visceral fat
  (VAT) and bone, and the SMPL body fitted to it. Local only: `~/rehab-agent-data/kinematics/hit/dataset/hf_test`
  (23 MB). No subject ids or images go into the repository, only aggregates.
  Checked 2026-12-05 against the official release `hit_dataset_v1.0.zip` (the owner's copy from the HIT site): all
  40 test subjects match on their SMPL fit, and their MRI labels are identical voxel for voxel. Only the file
  numbering differs. The official files already store the scan as (rows, columns, slices), which confirms the
  transpose used here.
- **Consistency:** the LabValidation HSMR sequences from the benchmark (round 2, stored frames, one camera), 9
  subjects with video, all their trials, with each subject's recorded sex, height and mass.

**Quantities, per subject and region.**
- SAT fraction = subcutaneous fat volume / body volume (lean + visceral + subcutaneous + bone), in percentage points.
- Regions from the subject's own SMPL joints, along the body's long axis: **legs** (below the mean hip-joint
  level) and **trunk** (hip level to mean shoulder-joint level). Head and arms are left out: the scans hold the arms
  overhead. **Whole** = legs + trunk.
- **Trunk share** = trunk SAT / (trunk + legs SAT), the "where does the fat sit" number.
- **MRI truth:** voxel counts × each slice's voxel size. The scan axes are transposed as in HIT's own loader;
  checked on one subject: 83 % of the body voxels fall inside the fitted SMPL surface, and the rest lie along its edge.

**Predictions, all from HIT with the subject's own pose and position and HIT's default (lying, compressed)
setting, sampled on a 5 mm grid inside each predicted body's own surface:**
- **P1, own shape:** the subject's first 10 fitted SMPL shape parameters. This is the best case: a perfect body surface.
- **P2, sex + height + mass:** the smallest shape parameters (least squares from zero) of the subject's sex whose
  standing body has the subject's height and volume, both taken from P1's standing body (so density cancels). This
  is the case where the shape carries nothing beyond height and mass.
- **P0, sex average:** shape parameters zero.

**Expected result (judged):**
1. **P1 tracks MRI:** whole SAT fraction, Pearson r ≥ 0.80 for men and for women separately, and MAE ≤ 5 points.
2. **P2 is useful but weaker:** whole SAT fraction r ≥ 0.60 per sex, MAE ≤ 6 points, and P2's MAE below P0's.
3. **Distribution needs the shape:** trunk share, P1 r ≥ 0.5 per sex; P2 r < 0.5 per sex. If P2 reaches 0.5, height
   and mass alone already carry the distribution; if P1 misses 0.5, HIT does not deliver a personal distribution
   even from a perfect surface.
4. **Same person, same answer (LabValidation):** HSMR shape (median over each trial's valid frames, converted to the
   female space for women), held to the subject's height and mass (density 1000 kg/m³, the repository's
   convention): whole SAT fraction across one subject's trials, within-subject SD ≤ 1 point on average, and ICC(1,1)
   over subjects ≥ 0.9.
5. **The female conversion is small:** fitting female shape parameters to HSMR's male-space standing body leaves a
   vertex RMS ≤ 10 mm (median over the female LabValidation trials).

- With 15 and 25 subjects, r has wide confidence intervals; they are reported (Fisher z, 95 %).
- MRI's 20 mm slices and the fitted surface's edge error act equally on P0, P1 and P2.
- **Not tested here:** how close HSMR's shape is to a person's real shape (no surface scans of the LabValidation
  subjects), and anything about visceral fat or individual muscles.
- **Before approval:** the code may run on one HIT test subject and one LabValidation trial to check it works;
  no error against MRI is computed.
