"""Pressure along the airway from a solved case: cell pressures averaged in slabs along one axis.

    python pressure_profile.py CASE_DIR --axis z --slab-mm 2 --out profile.json

Needs cell centres (OpenFOAM: postProcess -func writeCellCentres -latestTime, done by this script through conda).
Kinematic pressure x 1.2 kg/m^3 = Pa. The slabs where the pressure falls fastest are the bottlenecks as the flow
feels them, which need not be the smallest cross-section.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess

import numpy as np

ENV = os.path.expanduser("~/rehab-agent-data/airway/envs/openfoam")


def read_internal(path, vector=False):
    txt = open(path).read()
    m = re.search(r"internalField\s+nonuniform\s+List<\w+>\s*\n?(\d+)\s*\n?\(", txt)
    n = int(m.group(1))
    body = txt[m.end(): m.end() + txt[m.end():].index("\n)")]
    if vector:
        return np.array(re.findall(r"\(([^)]+)\)", body), dtype=object)[:n].tolist() and \
            np.array([[float(v) for v in t.split()] for t in re.findall(r"\(([^)]+)\)", body)[:n]])
    return np.array(body.split()[:n], dtype=float)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--axis", default="z")
    ap.add_argument("--slab-mm", type=float, default=2.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    c = os.path.abspath(a.case)
    times = sorted((d for d in os.listdir(c) if re.fullmatch(r"\d+(\.\d+)?", d) and d != "0"), key=float)
    t = times[-1]
    if not os.path.exists(f"{c}/{t}/C"):
        subprocess.run([os.path.expanduser("~/miniconda3/bin/conda"), "run", "-p", ENV, "bash", "-c",
                        f"cd {c} && postProcess -func writeCellCentres -time {t} > log.cellCentres 2>&1"], check=True)
    p = read_internal(f"{c}/{t}/p") * 1.2
    C = read_internal(f"{c}/{t}/C", vector=True) * 1000.0
    ax = "xyz".index(a.axis)
    edges = np.arange(C[:, ax].min(), C[:, ax].max() + a.slab_mm, a.slab_mm)
    idx = np.digitize(C[:, ax], edges)
    rows = [{"pos_mm": float((edges[i - 1] + edges[i]) / 2), "p_pa": float(p[idx == i].mean())}
            for i in range(1, len(edges)) if np.any(idx == i)]
    pr = np.array([r["p_pa"] for r in rows])
    drop = np.abs(np.diff(pr))                               # pressure change between neighbouring slabs
    order = np.argsort(drop)[::-1][:3]
    total = float(pr.max() - pr.min())
    res = {"case": c, "time": t, "axis": a.axis, "slab_mm": a.slab_mm, "rows": rows, "range_pa": total,
           "steepest_drops": [{"between_mm": [rows[i]["pos_mm"], rows[i + 1]["pos_mm"]], "drop_pa": float(drop[i])}
                              for i in order]}
    json.dump(res, open(a.out, "w"), indent=1)
    print(f"pressure range {total:.1f} Pa; steepest drops: " + ", ".join(f'{d["drop_pa"]:.2f} Pa at {a.axis}={d["between_mm"][0]:.0f}..'
                                                 f'{d["between_mm"][1]:.0f} mm' for d in res["steepest_drops"]))


if __name__ == "__main__":
    main()
