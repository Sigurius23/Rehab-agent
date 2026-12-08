# Open tasks and future directions (snapshot 2026-12-07)

One readable list of everything open. The source of truth stays the plan (`plan/nodes/`, one note per item; the map
`plan/MAP.md` is regenerated from it by `python3 plan/build.py`). Names in `code` are plan note names. Status words:
**open** (not started or under way), **blocked** (waits on a decision or hardware), **planned** (a test not yet run),
**failed** (a test that ran and did not meet its expected result; the step stays open).

## 1. Waiting on you

Actions only you can take
- **Push.** 83 local commits on `feat/sensor-sole` are not on GitHub (force-plate check, video benchmark, review
  experiments, sole prototype, tissue animation, lifestyle simulation). Nothing is pushed without your go-ahead.
- **Your own data for the tissue animation and the simulation:** a training video plus your height, mass and sex;
  the tape measurements (`docs/tape-measurements.md`); booking the DXA scan (DXA makes the fat display measured
  instead of estimated, and is the test for the simulation, `t-nutrition-dxa`).
- **Approve expected results before tests run:** `t-tissue-display-pattern` (fat pattern within regions against MRI),
  and 17 planned tests that still have no expected result written (listed in `plan/MAP.md`, "Needs your input").
- **Stop rule** for the priority-1 step `sole-physical-prototype` (a number, a date, an owner).

Open decisions (23)
- Purchases and enquiries: `d-prototype-materials` (printed prototype and coupon test), `d-fabricator-enquiry`
  (flex boards), `d-moticon-enquiry` (in-shoe sensor quote), `d-imu-trackers` (Xsens DOT set), `d-suit-bench-hardware`
  (ESP32 and motors), `d-sikidar-account` (SimTK account).
- Project direction: `d-budget-and-time`, `d-commercial-route`, `d-compute-location`, `d-feature-release-rule`,
  `d-freeze-scope` (freeze work that rests on no measurement), `d-repo-visibility` (public or private),
  `d-wearables-tier`, `D-09` (SKEL/SMPL licensing beyond research).
- Pipeline and data: `D-01` (fixed tripod or moving camera), `D-04` (ground truth: LabValidation, then a gait lab),
  `D-07` (data jurisdiction and retention), `D-10` (gravity reference for single-camera captures; the animation now
  levels from the heel bones, which may answer part of it), `D-11` (single-camera front end).
- Clinical and safety: `D-02` (MRI/CT access for Tier A), `D-03` (clinical acceptance thresholds), `D-05`
  (exoskeleton safety owner), `D-06` (patient-facing surface).

## 2. Current focus: tissue animation and lifestyle simulation (goal: early January 2027)

Done so far: any video -> animation in one command (`run_video.sh`), levelled bodies, box and seat props, heights
from video close to mocap, panels that face the person, tape/DXA-driven fat display, nine LabValidation people
rendered; lifestyle simulation prototype (food, drinks, sleep, training -> fat, lean, sleep, recovery) shown on the
animation for any day of a plan (`run_sim_week.sh`).

Open
- **Run on your own training video** (needs your data, section 1).
- **`t-tissue-display-pattern`** (planned): does HIT's layout, scaled to true amounts, match MRI within regions?
- **`t-nutrition-dxa`** (planned): predicted vs measured DXA change over 8-12 weeks; the only real test of the
  simulation. Needs an expected result and the DXA scans.
- `idea-calibrate-the-lifestyle-simulation-from-the-person`: learn true maintenance energy from a weight
  log (the largest uncertainty, now +-15 %).
- `idea-where-fat-leaves-the-body-a-regional`: regional rule (visceral allometry, sex, diet type)
  instead of HIT's size-based layout.
- `idea-validate-the-recovery-state-against-measured-readiness`: the per-muscle recovery colours are assumptions.
- `idea-video-jump-and-box-heights-estimate-the`: subject 2 box still 0.10 m high, rebound jump high,
  forward travel not shown.
- `idea-catch-hsmr-pose-errors-in-seated-phases`: some seated frames come out standing (subject 7).
- `idea-body-outline-from-tape-measurements`: tape changes colours, not the body outline.
- `idea-interactive-3d-viewer-for-the-tissue-animation`: rotate, toggle layers, scrub plan days.
- `idea-faster-person-detection-for-long-videos`: detection is 0.7 s per frame.
- Lower-evidence inputs kept as labelled options: `idea-gut-microbiome-inputs-to-the-lifestyle-simulation`,
  `idea-genetic-predisposition-as-a-simulation-input` (research: neither predicts diet response reliably yet).
- Earlier failed tests that shaped this: `t-tissue-hit-mri` (fat from body shape vs MRI) and
  `t-tissue-nhanes-regional` (avatar circumferences) did not meet their expected results.

## 3. Sense: measuring movement and forces

Video kinematics
- `kin-labvalidation` (open, priority 1): video kinematics against marker mocap. `t-kin-labvalidation` and
  `t-kin-pilot` failed; back end on OpenCap's markers passed; camera + simulated pelvis/thigh sensors passed,
  + shanks failed; `t-twin-bet-scaled-model` failed.
- `kin-volunteer-recording` (open): one volunteer, one exercise, our own hardware; `t-kin-volunteer` planned.
- `adapt-smallest-detectable-change` (open): repeat sessions; `t-smallest-detectable-change` planned.

Sensor sole
- `sole-physical-prototype` (open, priority 1; needs a stop rule): `t-prototype-press` planned.
- `sole-coupon-test` (open, needs materials): `t-coupon` planned.
- `sole-fabrication` (blocked on the fabricator enquiry).
- `sole-share-diagnostic` (open): why the left/right share fails; `t-share-lever-rule` planned.
  Force-plate check: centre of pressure passed; vertical force and left/right share failed.
- `sole-regional-pressure` (stage B, `t-regional` planned), `sole-insole-contact` (stage C, `t-insole` planned),
  `sole-footbed-layers` (`t-footbed` planned), `sole-spacing-converge` (`t-spacing-convergence` failed,
  `t-spacing-finer` planned), `sole-rebuild-reproducibility` (`t-rebuild-laptop` planned).

Haptic suit and wearables
- `suit-ble-bench` (`t-suit-ble` planned; needs ESP32 decision), `suit-slimevr-validation` (`t-slimevr` planned).

Forces
- `forces-session-measurement` (open): measured ground forces in our own session; `t-forces-session` planned.

## 4. Personalise: the person's body

- `twin-tier-a-subject` (blocked on MRI/CT access, D-02).
- `twin-bone-geometry` (`t-bone-geometry` planned), `twin-anatomy-into-geometry` (`t-anatomy-geometry` planned).
- `twin-personalised-foot` (`t-personalised-foot` planned), `foot-capture-pilot` (`t-foot-capture-pilot` planned).
- Airway: nasal template CFD with swelling done; throat by tongue position done for volume only (1.25 mm speech MRI
  is too coarse for flow). Nose to throat on a public CT (NasalSeg P004): 9.5 Pa at 15 L/min, reliable; MPI runs
  match serial within 0.4 % at 3.3x (4 cores). Personal airflow needs a CT/MRI at 0.5-0.8 mm (same access as D-02) and a check against
  rhinometry. Details: `docs/research-airway-simulation.md`.

## 5. Simulate: loads and muscles

- `sim-loads-measured-forces` (`t-loads-measured-forces` planned), `sim-joint-load-scenarios`
  (`t-joint-load-scenarios` planned).

## 6. Act: cues and assistance

- `cues-clinician-review` (blocked: needs a clinician), `arch-realtime-path` (`t-arch-realtime-path` planned).
- `exo-assist-simulation` (`t-exo-assist` planned), `exo-hardware` (blocked: safety owner, D-05).

## 7. How we work

- `build-windows` (`t-build-windows` planned), `t-claude-md-fresh-session` (planned).

## 8. Future directions (ideas, not yet steps)

Body and tissue
- Fat from photos and the body surface (`idea-fat-from-surface`), smart scale (`idea-smart-scale`), personal muscle
  architecture (`idea-muscle-architecture`), MRI/CT bone segmentation (`idea-bone-segmentation`), fascia and nerves
  (`idea-anatomy-graph`, `idea-fascia-it-band`, `idea-peripheral-nerves`), thoracolumbar spine model
  (`idea-thoracolumbar-model`), automatic re-personalisation each session (`idea-auto-repersonalise`), a parameter
  registry with provenance and uncertainty (`idea-parameter-registry`).

Movement and capture
- Gait and balance (`idea-gait-balance`), head/neck/scapula posture (`idea-head-neck-scapula`), breathing
  (`idea-breathing`), phone-only capture (`idea-phone-only-capture`, `idea-one-camera-robust-signals`), knee
  projection angle where well conditioned (`idea-fppa-deep-flexion`), pain input (`idea-pain-input`).

Forces, loads and muscles
- More joint loads (`idea-more-joint-loads`), knee detail and inputs (`idea-knee-detail`, `idea-knee-inputs`),
  ligament and cartilage stress (`idea-ligament-cartilage-fe`), muscle stress and stretch map
  (`idea-muscle-stress-stretch`), cumulative load per distance (`idea-cumulative-load`), external load
  (`idea-external-load`), metabolic cost (`idea-metabolic-cost`), EMG-informed forces and validation
  (`idea-emg-reflex`, `idea-gait120-emg`), controller comparisons (`idea-motor-control-comparators`), predictive
  re-simulation (`idea-predictive-resimulation`), model assumptions to fix (`idea-model-assumptions`), implants and
  bone density (`idea-implants-bone-density`), lab reference protocol (`idea-lab-reference-protocol`), insole load
  split vs force plates (`idea-insole-split-knee-load`), balance board (`idea-balance-board`).

Foot and footwear
- Personalised footwear from the foot scan (`idea-personalised-footwear`), foot visualisation pipeline
  (`idea-foot-visual-pipeline`), foot-capture comparison (`idea-foot-capture-comparison`), movement personalisation
  (`idea-movement-personalisation`), MuJoCo/MyoSuite contact (`idea-mujoco`), comparator foot models
  (`idea-sikidar`, `idea-plantar-fascia-strain-model`), five-toe foot (`idea-synergy-toes`), higher-resolution sole
  (`idea-t1-candidate`), open insole datasets (`idea-insole-datasets`), GPU uncertainty runs (`idea-uncertainty-runs`).

Brain and nerves
- Brain activity with movement (`idea-brain-activity`), neural motor-control chain (`idea-neural-motor-chain`).

Recommendations and assurance
- Exercise recommendations from the twin (`idea-exercise-recommendation`), validation as an assurance case
  (`idea-assurance-case`), EU compliance before any device leaves the lab (`idea-eu-compliance`).
