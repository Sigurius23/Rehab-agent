#!/usr/bin/env bash
# Mesh and solve one case built by build_case.py (serial); writes summary.json (pressure drop in Pa, resistance).
#   run_case.sh CASE_DIR [NPROCS]
set -euo pipefail
C=$(realpath "$1"); N=${2:-8}
E=~/rehab-agent-data/airway/envs/openfoam
# serial: the conda-forge OpenFOAM 2412 build ships the dummy Pstream (no MPI)
~/miniconda3/bin/conda run -p $E bash -c "cd $C && rm -rf processor* && blockMesh > log.blockMesh 2>&1 && \
  snappyHexMesh -overwrite > log.snappy 2>&1 && checkMesh > log.checkMesh 2>&1 && simpleFoam > log.simpleFoam 2>&1"
python3 - "$C" <<'P'
import json, sys, glob, re
c = sys.argv[1]
last = lambda name: float(open(glob.glob(f"{c}/postProcessing/{name}/*/surfaceFieldValue.dat")[0]).read().split("\n")[-2].split()[-1])
case = json.load(open(f"{c}/case.json"))
rho = 1.2
pin, pout, q = last("pIn"), last("pOut"), last("qOut")
cells = re.search(r"cells:\s+(\d+)", open(f"{c}/log.checkMesh").read())
conv = re.findall(r"SIMPLE solution converged in (\d+)", open(f"{c}/log.simpleFoam").read())
s = {"flow_lpm": case["flow_lpm"], "q_m3s": q, "dp_pa_from_atmosphere": -pout * rho, "dp_static_pa": (pin - pout) * rho,
     "resistance_pa_per_ml_s": -pout * rho / (q * 1e6), "cells": int(cells.group(1)) if cells else None,
     "converged_iterations": int(conv[-1]) if conv else None, "level": case["level"], "cell_mm": case["cell_mm"]}
json.dump(s, open(f"{c}/summary.json", "w"), indent=1)
print(json.dumps(s))
P
