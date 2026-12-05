---
type: "step"
title: "Tissue animation from training video (HIT fat and lean on the SKEL skeleton)"
status: "open"
area: "person-model"
parent: "[[goal-twin-layers]]"
priority: "2"
source: "owner 2026-12-05"
updated: "2026-12-05"
---
# Tissue animation from training video (HIT fat and lean on the SKEL skeleton)

**Goal (owner, 2026-12-05): by early January 2027, turn a training video into a personalised animation that shows
the person's skeleton with their fat and lean tissue.**

```
video ─► HSMR (SKEL pose per frame + SMPL-male body shape)            already runs (kinematics benchmark)
      ─► body shape for the person's sex, held to measured height and mass
      ─► HIT (Keller et al., CVPR 2024): subcutaneous fat, lean tissue, bone inside the body
      ─► animation: SKEL bones + fat and lean surfaces posed per frame ─► MP4 + 3D viewer
```

- **Tier C, an estimate, not a measurement** (`docs/accuracy.md`, `fat-distribution/measurement-notes.md`). HIT
  infers the inside from the outside, statistically, from 157 men and 241 women scanned lying down in one German
  MRI cohort.
- **HIT's "fat" is subcutaneous fat only.** At training it merges visceral fat into lean tissue, so "lean" means
  muscle, organs and visceral fat together, and the animation must say so.
- **Licences:** HIT's code needs the author's permission before commercial use. The model files and dataset carry the
  Max Planck licence the owner accepted on 2026-12-05. SMPL and SKEL are as before. None of these files are in the
  repository.
- **Local setup** (outside the repository): environment `~/rehab-agent-data/kinematics/envs/hit` (Python 3.10, torch
  2.7.1 cu128; build script and log in `kinematics/hit/`). HIT is pinned at 43e20b2 in `upstream/`, with its config
  pointed at local folders. `psbody.mesh` is replaced by a stand-in that only satisfies the import, because it does not
  build against Boost 1.86 and HIT uses it only for debug viewers. Smoke test on the average male and female bodies:
  fat, lean and bone meshes come out (2026-12-05).
- **SKEL's male skin is SMPL male** (template and the first 10 shape directions identical), so HSMR's shape goes into
  HIT male unchanged. For women it is converted to the female shape space (test below).

**First animation (2026-12-05).** `validation/runs/tissue_hit/animate/` (three steps, see its README): LabValidation
subject 10, `squats1`, Cam2 (772 frames at 60 fps, 2.6 min on the RTX 5090). Video | SKEL skeleton with HIT's lean
tissue on the person's left half | HIT's subcutaneous fat coloured by thickness (0–40 mm). Output stays local
(`~/rehab-agent-data/kinematics/hit/anim/`): the participant's video is LabValidation data, not ours to publish.
- Person shape: HSMR's shape converted to the female space (vertex RMS 7.0 mm), held to 1.60 m and 60 kg (exact).
- Per-frame SMPL pose fitted to SKEL's skin: vertex RMS median 8.3 mm, 95th percentile 19.7 mm, max 24.9 mm. SKEL's
  bones rebuilt from one rigid transform each: worst error 5.1 mm.
- Fat thickness on the outer surface: median 19 mm, 95th percentile 45 mm. Not checked against anything; the MRI test
  (`t-tissue-hit-mri`) is what checks HIT's numbers.
- Known limits: feet are held on a floor (wrong in a jump's flight phase); where the fat layer is too thin for HIT's
  surface extraction (shins, feet, hands, face) grey skin shows; the root is not translated, so walking stays in place.

**What the MRI test changes (2026-12-05, `t-tissue-hit-mri`, not met).** HIT's fat estimate follows the person's sex,
height and mass; their detailed shape adds almost nothing (r 0.98), and it compresses people towards the cohort
average (between-person SD 1–2 points against 7 in MRI). The animation therefore shows a plausible fat pattern for
a body of that sex, height and mass, labelled as such, not a measured personal pattern. A personal pattern needs a
measurement (DXA regional fat, or MRI), which the person model can already take (`person dxa`), or a better shape-to-
fat model.
