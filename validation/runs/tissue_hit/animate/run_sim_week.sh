#!/usr/bin/env bash
# The tissue animation on day N of a simulated plan (pipeline/rehabtwin/lifestyle_sim.py), on the same training video:
#   run_sim_week.sh OUT_DIR SIM_JSON DAY VIDEO SEQ [extra render.py args]
# OUT_DIR is a finished run_video.sh / run_labval.sh folder (its person.json is the plan's start). The body is refitted
# to the simulated mass on DAY (fat + fat-free, median of the Monte Carlo), its HIT fat layer is scaled so the fat
# volume changes by the simulated fat ratio, and the lean tissue is coloured by that day's recovery per muscle group.
# Output: OUT_DIR/sim_day<DAY>/. Tier C prototype: a scenario, not a prediction for the person.
set -euo pipefail
[ $# -ge 5 ] || { sed -n 2,6p "$0"; exit 1; }
OUT=$(realpath "$1"); SIM=$(realpath "$2"); DAY=$3; VID=$(realpath "$4"); SEQ=$(realpath "$5"); shift 5
HERE=$(cd "$(dirname "$0")" && pwd)
K=~/rehab-agent-data/kinematics
H=$K/envs/hit/bin/python
D=$OUT/sim_day$DAY
mkdir -p "$D"
read SX HT MS < <($H -c "
import json
p = json.load(open('$OUT/person.json')); r = json.load(open('$SIM')); b = r['band']
d = min($DAY, len(b['fat_kg']['p50'])) - 1
print({'female': 'f', 'male': 'm'}[p['gender']], p['height_m'], round(b['fat_kg']['p50'][d] + b['ffm_kg']['p50'][d], 2))")
echo "day $DAY: mass $MS kg (start $(python3 -c "import json;print(json.load(open('$OUT/person.json'))['mass_kg'])") kg)"
$H "$HERE/person_shape.py" --seq "$SEQ" --sex "$SX" --height "$HT" --mass "$MS" --out "$D/person.json"
(cd $K/upstream/IsshikiHugh/HSMR && $K/envs/hsmr/bin/python "$HERE/skel_frames.py" --seq "$SEQ" --person "$D/person.json" \
  --skel-dir data_inputs/body_models/skel --out "$D/frames.npz")
PYOPENGL_PLATFORM=egl $H "$HERE/render.py" --person "$D/person.json" --frames "$D/frames.npz" --video "$VID" --seq "$SEQ" \
  --sim "$SIM" --sim-day "$DAY" --sim-ref-person "$OUT/person.json" --out "$D/day${DAY}_tissue.mp4" "$@"
