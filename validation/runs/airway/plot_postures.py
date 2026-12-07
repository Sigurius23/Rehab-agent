"""Pharyngeal airway at different tongue positions (USC speech MRI, one subject): cross-section along the airway and
volume, both repeat scans, so the scan-to-scan spread is visible next to the posture differences.

    python plot_postures.py --seg ~/rehab-agent-data/airway/usc_speech_mri/seg_v2 --out airway_postures.png
"""
from __future__ import annotations

import argparse
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

POSTURES = [("28_breathe", "quiet breathing"), ("01_beet", "/i/ 'beet': tongue high, forward"),
            ("10_boot", "/u/ 'boot': tongue high, back"), ("06_pot", "/a/ 'pot': tongue low, back"),
            ("29_clench", "teeth clenched"), ("33_hold", "breath held")]
COLS = ["#2a78d6", "#eb6834", "#1baf7a", "#6250d6", "#e87ba4", "#eda100"]
INK, MUTED, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seg", default="~/rehab-agent-data/airway/usc_speech_mri/seg_v2")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    S = os.path.expanduser(a.seg)
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": MUTED, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6), facecolor=SURFACE, gridspec_kw={"width_ratios": [1.6, 1]})
    vols = []
    for (key, name), col in zip(POSTURES, COLS):
        r1 = json.load(open(f"{S}/{key}.json"))
        r2p = f"{S}/{key}_r2.json"
        r2 = json.load(open(r2p)) if os.path.exists(r2p) else None
        x0 = r1["x_mm"][0]
        ax[0].plot(np.array(r1["x_mm"]) - x0, r1["csa_mm2"], color=col, lw=1.8, label=name)
        if r2:
            ax[0].plot(np.array(r2["x_mm"]) - x0, r2["csa_mm2"], color=col, lw=0.8, ls="--")
        vols.append((name, r1["volume_ml"], r2["volume_ml"] if r2 else None, col))
    ax[0].set_xlabel("distance down the throat from the top of the box (mm)")
    ax[0].set_ylabel("cross-section (mm²)")
    ax[0].set_title("Throat cross-section by tongue position (solid: scan 1, dashed: repeat)", loc="left", color=INK)
    ax[0].legend(frameon=False, fontsize=8)
    for i, (name, v1, v2, col) in enumerate(vols):
        ax[1].plot([v1, v2] if v2 else [v1], [i, i] if v2 else [i], "-o", color=col, ms=6)
    ax[1].set_yticks(range(len(vols)), [v[0] for v in vols])
    ax[1].invert_yaxis()
    ax[1].set_xlabel("airway volume in the box (ml), scan and repeat")
    ax[1].set_title("Volume (repeatable)", loc="left", color=INK)
    fig.text(0.01, 0.01, "One subject (USC 75-speaker speech MRI, Lim et al. 2021), 1.25 mm voxels, supine. Slice-wise "
             "half-maximum segmentation behind the tongue. The single narrowest slice is not repeatable; "
             "volume is.", color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(a.out, dpi=130, facecolor=SURFACE)
    print(a.out)


if __name__ == "__main__":
    main()
