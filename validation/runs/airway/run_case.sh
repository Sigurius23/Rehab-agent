#!/usr/bin/env bash
# Mesh and solve one case built by build_case.py (serial, or MPI with NPROCS > 1); writes summary.json (pressure drop in Pa, resistance).
#   run_case.sh CASE_DIR [NPROCS]
set -euo pipefail
C=$(realpath "$1"); N=${2:-1}
E=~/rehab-agent-data/airway/envs/openfoam
# The conda-forge build links the dummy Pstream by RPATH; the real MPI one is in lib/mpich-3.3, so parallel runs
# preload it for the OpenFOAM tools only (preloading it for mpirun itself fails).
if [ "$N" -le 1 ]; then
  ~/miniconda3/bin/conda run -p $E bash -c "cd $C && rm -rf processor* && blockMesh > log.blockMesh 2>&1 && \
    snappyHexMesh -overwrite > log.snappy 2>&1 && checkMesh > log.checkMesh 2>&1 && simpleFoam > log.simpleFoam 2>&1"
else
  cat > $C/system/decomposeParDict <<D
FoamFile { version 2.0; format ascii; class dictionary; object decomposeParDict; }
numberOfSubdomains $N;
method scotch;
D
  P="mpirun -np $N env LD_PRELOAD=$E/lib/mpich-3.3/libPstream.so"
  # mesh in parallel, then give every processor the case's initial fields (processor patches come from setConstraintTypes)
  ~/miniconda3/bin/conda run -p $E bash -c "cd $C && rm -rf processor* && blockMesh > log.blockMesh 2>&1 && \
    decomposePar -force -no-fields > log.decomposePar 2>&1 && $P snappyHexMesh -parallel -overwrite > log.snappy 2>&1 && \
    for d in processor*; do rm -rf \$d/0; cp -r 0 \$d/0; done && \
    $P checkMesh -parallel > log.checkMesh 2>&1 && $P simpleFoam -parallel > log.simpleFoam 2>&1"
fi
python3 - "$C" <<'P'
import json, sys, glob, re
c = sys.argv[1]
last = lambda name: float(open(glob.glob(f"{c}/postProcessing/{name}/*/surfaceFieldValue.dat")[0]).read().split("\n")[-2].split()[-1])
case = json.load(open(f"{c}/case.json"))
rho = 1.2
pin, pout, q = last("pIn"), last("pOut"), last("qOut")
cells = re.search(r"cells:\s+(\d+)", open(f"{c}/log.checkMesh").read())
log = open(f"{c}/log.simpleFoam").read()
conv = re.findall(r"SIMPLE solution converged in (\d+)", log)
cont = re.findall(r"continuity errors : sum local = ([0-9.eE+-]+)", log)
cont = float(cont[-1]) if cont else None
# outlet pressure drift over the last 10 % of iterations (relative)
po = [float(l.split()[-1]) for l in open(glob.glob(f"{c}/postProcessing/pOut/*/surfaceFieldValue.dat")[0]) if l[:1].isdigit()]
k = max(len(po) // 10, 1)
drift = abs(po[-1] - po[-k - 1]) / max(abs(po[-1]), 1e-12) if len(po) > k else None
s = {"flow_lpm": case["flow_lpm"], "q_m3s": q, "dp_pa_from_atmosphere": -pout * rho, "dp_static_pa": (pin - pout) * rho,
     "resistance_pa_per_ml_s": -pout * rho / (q * 1e6), "cells": int(cells.group(1)) if cells else None,
     "converged_iterations": int(conv[-1]) if conv else None,
     "continuity_sum_local": cont, "p_out_drift_last10pct": drift,
     # a run counts only if mass is conserved and the outlet pressure has settled; otherwise the numbers are artefacts
     "reliable": bool(cont is not None and cont < 1e-3 and (conv or (drift is not None and drift < 0.01))), "level": case["level"], "cell_mm": case["cell_mm"]}
json.dump(s, open(f"{c}/summary.json", "w"), indent=1)
print(json.dumps(s))
P
