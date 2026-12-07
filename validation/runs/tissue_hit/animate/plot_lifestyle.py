"""Chart of a lifestyle_sim result (any Python with matplotlib, e.g. the HIT environment):

    python plot_lifestyle.py result.json --out result.png

Small multiples on one time axis: fat mass and fat-free mass (median and 10-90 % band of the Monte Carlo), sleep,
and per-muscle-group readiness (one hue, light = fatigued). One measure per axis.
"""
from __future__ import annotations

import argparse
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BLUE, ORANGE, INK, MUTED, SURFACE = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#fcfcfb"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("result")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Simulated plan")
    a = ap.parse_args()
    r = json.load(open(a.result))
    b, m = r["band"], r["middle"]
    days = np.arange(1, len(m["weight_kg"]) + 1)
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                         "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(4, 1, figsize=(8, 9), sharex=True, facecolor=SURFACE,
                           gridspec_kw={"height_ratios": [1, 1, 0.7, 1.1]})
    for k, (key, colour, label) in enumerate((("fat_kg", ORANGE, "Fat mass (kg)"),
                                              ("ffm_kg", BLUE, "Fat-free mass (kg)"))):
        x = ax[k]
        x.fill_between(days, b[key]["p10"], b[key]["p90"], color=colour, alpha=0.18, lw=0)
        x.plot(days, b[key]["p50"], color=colour, lw=2)
        x.set_ylabel(label)
        x.grid(axis="y", color="#e6e5e0", lw=0.6)
        x.annotate(f'{b[key]["p50"][-1]:.1f} kg  (10-90 %: {b[key]["p10"][-1]:.1f}-{b[key]["p90"][-1]:.1f})',
                   (days[-1], b[key]["p50"][-1]), xytext=(-4, 8), textcoords="offset points", ha="right",
                   color=INK)
    start = r["start"]
    ax[0].set_title(f'{a.title}\nstart {start["weight_kg"]:.0f} kg, fat {start["fat_kg"]:.1f} kg '
                    f'({start["fat_source"]}); band = effect and maintenance uncertainty', loc="left", color=INK,
                    fontsize=9)
    x = ax[2]
    x.plot(days, b["sleep_h"]["p50"], color=INK, lw=1.5)
    x.set_ylabel("Sleep (h)")
    x.set_ylim(0, max(9, max(b["sleep_h"]["p50"]) + 0.5))
    x.grid(axis="y", color="#e6e5e0", lw=0.6)
    groups = list(b["readiness"])
    R = np.array([b["readiness"][g]["p50"] for g in groups])
    x = ax[3]
    im = x.imshow(R, aspect="auto", cmap="Blues", vmin=0, vmax=1, extent=(0.5, days[-1] + 0.5, len(groups) - 0.5, -0.5),
                  interpolation="nearest")
    x.set_yticks(range(len(groups)), groups)
    x.set_ylabel("Readiness")
    x.set_xlabel("Day")
    cb = fig.colorbar(im, ax=x, orientation="horizontal", fraction=0.08, pad=0.35, aspect=40)
    cb.set_label("readiness after the day (1 = recovered; model assumption, not validated)", color=MUTED)
    fig.text(0.01, 0.005, f'Tier C prototype. Mode: {r["mode"]}. Sources and evidence grades: '
             'docs/research-diet-simulation.md', color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(a.out, dpi=130, facecolor=SURFACE)
    print(a.out)


if __name__ == "__main__":
    main()
