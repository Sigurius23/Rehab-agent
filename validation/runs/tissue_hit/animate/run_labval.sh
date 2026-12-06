#!/usr/bin/env bash
# All three animation steps for one LabValidation trial (Cam2, the HSMR route of the round-2 benchmark).
#   run_labval.sh subject3 walking1 [extra render.py args...]
# Height, mass and sex come from the subject's sessionMetadata.yaml. Output: ~/rehab-agent-data/kinematics/hit/anim/<subject>_<trial>/
set -euo pipefail
S=$1; T=$2; shift 2
HERE=$(cd "$(dirname "$0")" && pwd)
D=~/rehab-agent-data
H=$D/kinematics/envs/hit/bin/python
SEQ=$D/kinematics/bench/runs_round2/$S/$T/hsmr_route/skel_seq.npz
META=$D/datasets/opencap-labvalidation/videos-synced/LabValidation_withVideos/$S/sessionMetadata.yaml
VID=$D/datasets/opencap-labvalidation/videos-synced/LabValidation_withVideos/$S/VideoData/Session0/Cam2/$T/${T}_syncdWithMocap.avi
OUT=$D/kinematics/hit/anim/${S}_${T}
mkdir -p "$OUT"
get() { grep -E "^$1:" "$META" | awk '{print $2}' | tr -d '\r'; }
case $T in DJ*) PROP=box ;; STS*) PROP=chair ;; *) PROP=none ;; esac   # the trial's setup (protocol), placed from the motion
HT=$(get height_m); MS=$(get mass_kg); SX=$(get sex)
[ -f "$OUT/person.json" ] || $H "$HERE/person_shape.py" --seq "$SEQ" --sex "$SX" --height "$HT" --mass "$MS" --out "$OUT/person.json"
[ -f "$OUT/frames.npz" ] || (cd $D/kinematics/upstream/IsshikiHugh/HSMR && \
  $D/kinematics/envs/hsmr/bin/python "$HERE/skel_frames.py" --seq "$SEQ" --person "$OUT/person.json" \
  --skel-dir data_inputs/body_models/skel --out "$OUT/frames.npz")
PYOPENGL_PLATFORM=egl $H "$HERE/render.py" --person "$OUT/person.json" --frames "$OUT/frames.npz" --video "$VID" --seq "$SEQ" --prop $PROP \
  --out "$OUT/${T}_tissue.mp4" "$@"
