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

**Plan changed 2026-12-05 (owner): where each number comes from.** The video's body shape is too weak to measure a
person (HSMR's shapes sit near the average), so the avatar is used to show, not to measure:

| Purpose | Input | How it is checked |
|---|---|---|
| The owner's own animation | **DXA once** (regional fat and lean; `person dxa`) + height, weight | A measurement; nothing to validate. Booking it is the owner's call |
| Other people, or between DXA scans | **Tape:** waist, thigh, calf, upper arm (`docs/tape-measurements.md`, NHANES's protocol) + height, weight → the NHANES regional model | [[t-tissue-nhanes-regional]] (the model); the tape removes the avatar-versus-tape gap |
| Where the fat sits **within** each region | HIT's 3D layout, scaled region by region to the numbers above | [[t-tissue-display-pattern]] (planned) |
| Motion | The training video → HSMR → SKEL | The kinematics benchmark |

- Avatar circumferences stay a research question (they would need 40 or more people measured by tape and phone,
  ISO 20685-1), not an input.
- The animation's labels say which source set the amounts: "measured (DXA, date)", "estimated from tape
  measurements", or "typical for this sex, height and weight (HIT)".

**NHANES regional test (2026-12-05, `t-tissue-nhanes-regional`, not met).** Tape circumferences carry where the fat
sits in NHANES (trunk-share R² 0.20 → 0.51 / 0.65). Circumferences measured on SMPL bodies do not: they follow height
and weight (r 0.99), so on the HIT MRI subjects they add nothing for men and +0.10 for women. The regional amounts in
the animation therefore come from DXA or a **tape** (the NHANES CIRC model, coefficients in
`validation/results/tissue_nhanes_models.json`), never from the avatar. Whether tape-based predictions hold against
MRI or DXA outside NHANES is still open.

**Tape and DXA drive the fat display (2026-12-06).** `animate/tape_tissue.py` turns a tape session (height, weight,
waist, thigh, calf, upper arm) into leg and trunk fat and lean with the NHANES CIRC model, and the same person's
size-only prediction (HW). The ratio TAPE / HW per region is the person's departure from people of their sex and
size; `render.py --tape` multiplies HIT's fat-layer thickness by it in the legs and in the trunk (smoothed across the
boundary; head and arms unchanged; the body outline is not changed). A DXA record (`person dxa` format) gives the
ratio measured / HW instead, labelled "measured (DXA, date)". The panel prints the two percentages and, for tape,
that real differences are larger (the model's predictions spread people 0.33–0.46 times as much as DXA).
- Each circumference is compared with what NHANES people of that sex, height and weight measure; more than 3 SD away
  is flagged as a likely measuring error. Ages outside 20–69 are flagged.
- Not checked: whether the scaled pattern looks right to a viewer, or matches a scan (t-tissue-display-pattern);
  home-taken tape against an examiner's; tape models against DXA or MRI outside NHANES.
- Research 2026-12-06: no published model in 2026 combines monocular video with validated regional fat. Shape-based
  regional prediction remains the Fenland 3D-shape work (npj Digit Med 2024; needs a phone scan, not video). The
  Shepherd/Heymsfield manifold regression (AJCN 2022) builds a 3D body from sex, height, weight, age and
  circumferences: a possible later step to make the avatar's outline follow the tape too.

**Nine people, second display version (2026-12-06).** `animate/run_labval.sh` renders any LabValidation trial with
the subject's own height, mass and sex. Rendered: subjects 2, 3, 4, 5, 7, 8, 9, 10, 11 (drop jumps, squats,
sit-to-stand; the walking videos are not on disk). Pose fit to SKEL's skin: vertex RMS median 8–14 mm per clip. What
the first batch showed, and the changes:
- Two clips crashed: HIT's `pose_unposed_tissue_mesh` builds a trimesh that merges a duplicate vertex, so per-vertex
  colours no longer matched. The lean surface is now posed by the same steps without the merge (`pose_tissue`).
- HIT's fat surface left grey and white holes (thigh, knee, belly in a squat) where it dips under the skin, and fat
  fragments on the face. The fat map is now drawn on the person's own skin: at each skin vertex, the distance to the
  nearer of HIT's lean tissue and bone, where HIT has fat nearby (a fat-surface vertex within 25 mm; a 10 mm gate
  zeroed 54 % of the pelvis and 34 % of the thigh because HIT's fat vertices are ~1 cm apart). Using lean alone put
  thick fat on knees and ankles (bone and tendon under the skin, no muscle); bone fixed that. Head, hands and feet
  are plain skin. No holes by construction.
- Jumps were pinned to the floor. HSMR's camera-frame pelvis track gives the lowest point's height (box ~0.5 m, flight
  ~0.5 m, landing 0) but reads up to 0.14 m in squats where the feet stay down, so heights are ramped in between
  0.15 and 0.30 m (`heights_from_track`), drawn over a floor plane. Informal check (not a pre-registered test): HSMR's pelvis height track against the
  mocap pelvis height (`ref_multi.mot`, pelvis_ty) in three drop jumps: range 0.66 vs 0.61 m, 0.87 vs 0.86 m,
  0.77 vs 0.73 m; r 1.00, 0.85, 0.88 (RMS 0.02-0.18 m).
- The frontal view hid knee and hip flexion (squats looked upright). The skeleton panel is now seen 45° from the
  person's right (`--skeleton-view`), the skeleton side; the fat map stays frontal. Deep squats now read as deep.
  Ankle parts join head, feet and hands as plain skin (SMPL's ankle weights cover the foot).
- Still open: every person's pattern looks alike because HIT's layout follows size (the tape/DXA step is what makes
  it personal); HSMR's pose errors pass through (e.g. subject 7, STSweakLegs1: some
  seated frames come out standing; the kinematics benchmark measures such errors).

**Box, seat, and a correction on heights (2026-12-06, third display version).** `render.py --prop box|chair`
(`run_labval.sh` picks it from the trial name: DJ box, STS chair, the trials' set-up) draws the prop from the motion:
- Seat: a slab on four legs under the buttocks; top = their lowest point in the 15 % most seated frames (0.50-0.51 m;
  LabValidation mocap has the hip centre at 0.59-0.69 m seated, so a seat near 0.5 m fits). The video poses slope the
  thighs lower towards the knees, so they dip into the seat's front. Shown throughout; see-through (30 %) in the fat
  panel so it does not hide the legs.
- Box: under the feet while the clip starts lifted; top = the height they are drawn at. It fades out over 8 frames
  once they leave it, because the body is drawn in place (forward travel is not tracked; mocap pelvis travels 0.6 m),
  so a fixed box would be landed on.
- Correction: the earlier informal check compared pelvis height ranges, which include the landing squat; it did not
  check foot heights. Box height from mocap (standing pelvis on the box, from the DJ trials, minus standing on the
  floor, from the walking and squat trials of the same session): 0.37 m (subject 5), 0.40 m (2), 0.39 m (9). The
  video track draws the box at 0.47-0.55 m, 0.1-0.17 m too high, and the rebound jump looks too high as well
  (foot clearance ~0.5 m in subject 5). Likely cause: the person walks 0.6 m towards Cam2, HSMR's depth is
  exaggerated (camera-frame z 15 -> 11), and the tilted camera turns travel in depth into apparent height. Not
  corrected; the skeleton panel now says "heights from video: approximate". A fix needs the floor plane (camera
  pitch and true depth), which a single uncalibrated video does not give directly.

**Any video in one command; level floor; person-facing panels (2026-12-07, fourth display version).**
- `animate/run_video.sh VIDEO OUT_DIR SEX HEIGHT_M MASS_KG [render args]` runs the whole route on any clip (the
  owner's own training videos): HSMR -> adapter -> body shape -> SKEL frames -> render. Tested from scratch on a
  view HSMR had not been run on (subject 3, squats1, Cam1, re-encoded to a portrait H.264 MP4 like a phone's).
- `animate/hsmr_dump.py`: HSMR's demo without its overlay video; dump identical to the demo's (max difference 0 in
  every field). Saves 4.5 of ~14 minutes for 710 frames; person detection (ViTDet, ~0.7 s per frame) is the rest.
- Tilted cameras rendered the body and floor tilted (LabValidation cameras 7-16 degrees). Everything is now rotated
  so the median heel-bone up axis is vertical (`gravity_rotation`).
- Heights: HSMR places the person with a 5000 px focal length, so depth is ~5x too large (LabValidation's phones:
  913 px). Rescaling depth to the camera's focal length (default 0.71 x the long side, a typical phone; `--focal-px`)
  and measuring height along the levelled vertical: box 0.36, 0.50, 0.36 m against mocap 0.37, 0.40, 0.39 m (before:
  0.51, 0.57, 0.50). Informal, the same three clips that showed the problem; not a test. Subject 2 is still 0.10 m
  high. Squats and sit-to-stand still stay on the floor (false lift up to 0.16 m, under the 0.15-0.30 ramp's top).
- The fat panel faces the person and the skeleton panel is 45 degrees to their right, whatever the camera's
  position (Cam1 sees subject 3 23 degrees off; a side-on phone clip would otherwise show the fat map side-on).

**Simulated plans on the animation (2026-12-07, prototype).** `pipeline/rehabtwin/lifestyle_sim.py` simulates a plan of
food, drink, sleep and training day by day (Hall 2011 energy model plus sourced modifiers, Monte Carlo band; evidence
in docs/research-diet-simulation.md). `animate/run_sim_week.sh OUT_DIR SIM_JSON DAY VIDEO SEQ` shows day N on the same
video: the body is refitted to the simulated mass (fat + fat-free, Monte Carlo median), HIT's fat layer for that body
is scaled so the fat volume (thickness x area over the body) changes by the simulated fat ratio from the start body,
and the lean tissue is coloured by that day's recovery per muscle group (red recovered, blue fatigued; SMPL parts ->
groups, trunk split front/back). Demo: an illustrative 12-week plan for the subject 3 Cam1 clip (63.5 -> 57.8 kg,
fat 18.9 -> 14.4 kg; layer scale 0.90 on top of HIT's own change). Tier C: a scenario, not a prediction; where fat
leaves the body follows HIT's layout for the new size, not a regional model.

