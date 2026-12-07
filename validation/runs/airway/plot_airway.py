"""Figure for the airway template runs: cross-section and pressure along the airway, pressure-flow curve, swelling.

    python plot_airway.py --data ~/rehab-agent-data/airway --out airway_template.png
"""
from __future__ import annotations

import argparse
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BLUE, ORANGE, AQUA, INK, MUTED, SURFACE = "#2a78d6", "#eb6834", "#1baf7a", "#0b0b0b", "#52514e", "#fcfcfb"


def j(p):
    return json.load(open(os.path.expanduser(p)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="~/rehab-agent-data/airway")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    D = os.path.expanduser(a.data)
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": MUTED, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
    fig, ax = plt.subplots(2, 2, figsize=(10, 7), facecolor=SURFACE)
    nostril = 54.0
    sets = [("decongested -0.5 mm", f"{D}/swell/sections_decongest_0.5mm.json", f"{D}/cases/carleton_decongest_0.5mm_q15_L2", AQUA),
            ("no swelling", f"{D}/template_carleton/sections.json", f"{D}/cases/carleton_q15_L2", BLUE),
            ("swollen +0.5 mm", f"{D}/swell/sections_regional_0.5mm.json", f"{D}/cases/carleton_regional_0.5mm_q15_L2", ORANGE)]
    x = ax[0, 0]
    for name, sec, case, col in sets:
        if os.path.exists(sec):
            r = j(sec)["rows"]
            x.plot([nostril - q["pos_mm"] for q in r], [q["area_mm2"] for q in r], color=col, lw=2, label=name)
    x.set_xlabel("distance from the nostril tip (mm)")
    x.set_ylabel("cross-section (mm²)")
    x.set_title("Cross-sectional area (what acoustic rhinometry measures)", loc="left", color=INK)
    x.legend(frameon=False)
    x = ax[0, 1]
    for name, sec, case, col in sets:
        p = f"{case}/profile.json"
        if os.path.exists(p):
            r = j(p)["rows"]
            x.plot([nostril - q["pos_mm"] for q in r], [q["p_pa"] for q in r], color=col, lw=2, label=name)
    x.set_xlabel("distance from the nostril tip (mm)")
    x.set_ylabel("pressure (Pa, relative to the room)")
    x.set_title("Pressure along the airway at 15 L/min", loc="left", color=INK)
    x.legend(frameon=False)
    x = ax[1, 0]
    pts = []
    for q in ("7.5", "15", "30"):
        s = f"{D}/cases/carleton_q{q}_L2/summary.json"
        if os.path.exists(s):
            d = j(s)
            pts.append((d["flow_lpm"], d["dp_pa_from_atmosphere"]))
    if pts:
        f_, p_ = zip(*pts)
        x.plot(f_[:2], p_[:2], "o-", color=BLUE, lw=2, ms=6)
        if len(f_) > 2:
            x.plot(f_[1:], p_[1:], "o--", color=BLUE, lw=1.2, ms=6, mfc="white")
            x.annotate("30 L/min: steady solver did not converge", (f_[2], p_[2]), xytext=(-150, 4),
                       textcoords="offset points", color=MUTED, fontsize=8)
        for a_, b_ in pts:
            x.annotate(f"{b_:.1f} Pa", (a_, b_), xytext=(4, -10), textcoords="offset points", color=INK)
    x.set_xlabel("flow through one side (L/min)")
    x.set_ylabel("pressure drop, nostril to nasopharynx (Pa)")
    x.set_title("Pressure-flow curve (one side, no swelling)", loc="left", color=INK)
    x = ax[1, 1]
    bars = []
    for name, sec, case, col in sets:
        s = f"{case}/summary.json"
        if os.path.exists(s):
            bars.append((name, j(s)["resistance_pa_per_ml_s"], col))
    if bars:
        x.bar([b[0] for b in bars], [b[1] for b in bars], color=[b[2] for b in bars], width=0.55)
        for i, b in enumerate(bars):
            x.annotate(f"{b[1]:.3f}", (i, b[1]), xytext=(0, 3), textcoords="offset points", ha="center", color=INK)
    x.set_ylabel("resistance at 15 L/min (Pa per ml/s)")
    x.set_title("Lining of the nasal cavity, swollen or shrunk", loc="left", color=INK)
    fig.text(0.01, 0.005, "Generic template: Carleton standardised nasal cavity (Liu et al. 2009, CC-BY 4.0), one side. Steady laminar "
             "OpenFOAM; Poiseuille check 1 %, mesh check 1.3 %.\n+1 mm swelling nearly closes the meatuses (not converged, "
             "not shown). Not a person's airway; not validated against measurement.", color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(a.out, dpi=130, facecolor=SURFACE)
    print(a.out)


if __name__ == "__main__":
    main()
