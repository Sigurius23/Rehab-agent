# Tissue from body shape (HIT): test and animation

Plan: `plan/nodes/tissue-animation.md` (the step) and `plan/nodes/t-tissue-hit-mri.md` (the test, with its expected
result). Everything runs in the HIT environment `~/rehab-agent-data/kinematics/envs/hit` except `skel_frames.py`,
which runs in the HSMR environment (it needs SKEL). Model files, data and outputs stay outside the repository.

| File | What it does |
|---|---|
| `hit_tools.py` | shape helpers (standing height and volume, fit to height and mass, male→female conversion) and HIT tissue fractions on a 5 mm grid |
| `score_mri.py` | checks 1–3: HIT against MRI on the HIT test split (`--dry-run`: one subject, no MRI numbers) |
| `score_labval.py` | checks 4–5: consistency across one person's LabValidation videos (`--dry-run`: one trial) |
| `animate/person_shape.py` | step 0: the person's shape from HSMR + sex, height, mass → `person.json` |
| `animate/skel_frames.py` | step 1 (HSMR env): SKEL skin and bones per frame → `frames.npz` |
| `animate/render.py` | step 2: HIT tissue surfaces posed per frame, rendered beside the video → MP4, PNG, GLB |

```
H=~/rehab-agent-data/kinematics/envs/hit/bin/python
$H animate/person_shape.py --seq skel_seq.npz --sex f --height 1.60 --mass 60 --out person.json
(cd ~/rehab-agent-data/kinematics/upstream/IsshikiHugh/HSMR && \
  ~/rehab-agent-data/kinematics/envs/hsmr/bin/python <repo>/validation/runs/tissue_hit/animate/skel_frames.py \
  --seq skel_seq.npz --person person.json --skel-dir data_inputs/body_models/skel --out frames.npz)
PYOPENGL_PLATFORM=egl $H animate/render.py --person person.json --frames frames.npz --video in.avi --out clip.mp4
```
