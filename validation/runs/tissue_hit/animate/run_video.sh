#!/usr/bin/env bash
# Any training video -> tissue animation, in one command (the route for the owner's own clips):
#   run_video.sh VIDEO OUT_DIR SEX HEIGHT_M MASS_KG [extra render.py args, e.g. --tape tape.json --prop chair]
#   SEX m|f; HEIGHT_M measured standing height (fixes the video's scale); MASS_KG body mass.
# Steps: HSMR's demo without its overlay video (hsmr_dump.py; one person, ~0.7 s per frame) -> the repository's adapter (pipeline/adapters/hsmr_to_skelseq.py) -> skel_seq.npz,
# then person_shape.py, skel_frames.py and render.py as in run_labval.sh. Each step is skipped if its output exists.
# OUT_DIR holds personal data (the person's video, shape and body measures): keep it outside the repository.
set -euo pipefail
[ $# -ge 5 ] || { sed -n 2,4p "$0"; exit 1; }
VID=$(realpath "$1"); OUT=$(realpath -m "$2"); SX=$3; HT=$4; MS=$5; shift 5
case $SX in m|f) ;; *) echo "SEX must be m or f"; exit 1 ;; esac
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../../.." && pwd)
K=~/rehab-agent-data/kinematics
HSMR=$K/upstream/IsshikiHugh/HSMR
H=$K/envs/hit/bin/python
P=$K/envs/hsmr/bin/python
export FVCORE_CACHE=$K/cache REHAB_UPSTREAM=$K/upstream
mkdir -p "$OUT"
STEM=$(basename "${VID%.*}")
NPY=$OUT/hsmr_out/HSMR-$STEM.npy
SEQ=$OUT/skel_seq.npz
log() { echo "[$(date +%H:%M:%S)] $*"; }
if [ ! -f "$NPY" ]; then
  log "HSMR on $STEM"
  (cd "$HSMR" && $P "$HERE/hsmr_dump.py" --input_path "$VID" --output_path "$OUT/hsmr_out" --rec_bs 32 --max_instances 1)
fi
if [ ! -f "$SEQ" ]; then
  log "adapter -> skel_seq.npz"
  $P "$REPO/pipeline/adapters/hsmr_to_skelseq.py" --hsmr-npy "$NPY" --video "$VID" \
    --skel-model-dir "$HSMR/data_inputs/body_models/skel" --out "$SEQ" --person-ref video --height-m "$HT" \
    --hsmr-root "$HSMR" --marker-yaml "$K/upstream/MarilynKeller/SMPL2AddBiomechanics/smpl2ab/data/bsm_markers.yaml"
fi
[ -f "$OUT/person.json" ] || { log "body shape"; $H "$HERE/person_shape.py" --seq "$SEQ" --sex "$SX" --height "$HT" --mass "$MS" --out "$OUT/person.json"; }
[ -f "$OUT/frames.npz" ] || { log "SKEL frames"; (cd "$HSMR" && $P "$HERE/skel_frames.py" --seq "$SEQ" --person "$OUT/person.json" \
  --skel-dir data_inputs/body_models/skel --out "$OUT/frames.npz"); }
log "render"
PYOPENGL_PLATFORM=egl $H "$HERE/render.py" --person "$OUT/person.json" --frames "$OUT/frames.npz" --video "$VID" --seq "$SEQ" \
  --out "$OUT/${STEM}_tissue.mp4" "$@"
log "done: $OUT/${STEM}_tissue.mp4"
