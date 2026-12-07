"""Regional mucosal swelling: blend an airway surface with its uniformly inflated version inside one region only.

    python regional_swell.py --base inward.stl --inflated swell_0.001m.stl --thickness-mm 1.0 \
        --axis z --from-mm -25 --to-mm 36 --ramp-mm 5 --scale 1000 --out swell_regional_1.0mm.stl

Both surfaces come from OpenFOAM (surfaceOrient with normals into the air, then surfaceInflate), which keeps every vertex
in the same order, so the swollen lining is base + w * d, where d is the per-vertex inflation clipped to the target
thickness (surfaceInflate overshoots at edges) and w is 1 inside the region, 0 outside, with a cosine ramp. Inlet and
outlet patches (any solid other than the wall) are never moved. Allergic swelling sits mainly on the turbinates and
septum of the nasal cavity proper, not in the skin-lined vestibule or the nasopharynx.
"""
from __future__ import annotations

import argparse

import numpy as np


def read(path):
    head, verts, solids = [], [], []
    cur = None
    for line in open(path):
        t = line.split()
        if t and t[0] == "solid":
            cur = t[1] if len(t) > 1 else "solid"
        if t and t[0] == "vertex":
            verts.append([float(x) for x in t[1:4]])
            solids.append(cur)
    return np.array(verts), np.array(solids)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--inflated", required=True)
    ap.add_argument("--thickness-mm", type=float, required=True)
    ap.add_argument("--axis", default="z")
    ap.add_argument("--from-mm", type=float, required=True)
    ap.add_argument("--to-mm", type=float, required=True)
    ap.add_argument("--ramp-mm", type=float, default=5.0)
    ap.add_argument("--scale", type=float, default=1000.0, help="surface units to mm")
    ap.add_argument("--wall", default="WALL")
    ap.add_argument("--decongest", action="store_true", help="move the lining outward instead (lumen widens)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    b, sb = read(a.base)
    f, sf = read(a.inflated)
    assert b.shape == f.shape and (sb == sf).all(), "surfaces do not correspond vertex for vertex"
    d = f - b
    n = np.linalg.norm(d, axis=1, keepdims=True)
    lim = a.thickness_mm / a.scale
    d = np.where(n > lim, d / np.maximum(n, 1e-12) * lim, d)
    pos = b[:, "xyz".index(a.axis)] * a.scale
    lo, hi, r = a.from_mm, a.to_mm, a.ramp_mm

    def ramp(x):
        return 0.5 - 0.5 * np.cos(np.pi * np.clip(x, 0, 1))
    w = ramp((pos - (lo - r)) / r) * ramp(((hi + r) - pos) / r)
    w[sb != a.wall] = 0.0
    # every copy of a point (STL repeats shared vertices per facet) gets the same, averaged shift, so the surface
    # stays closed (otherwise copies end up ~1e-8 m apart and the mesher sees holes)
    key = np.round(b / 1e-9).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    shift = w[:, None] * d
    acc = np.zeros((inv.max() + 1, 3))
    cnt = np.bincount(inv)
    for k in range(3):
        acc[:, k] = np.bincount(inv, weights=shift[:, k])
    out = b + (-1.0 if a.decongest else 1.0) * (acc / cnt[:, None])[inv]
    k = 0
    with open(a.base) as src, open(a.out, "w") as dst:
        for line in src:
            if line.lstrip().startswith("vertex"):
                p = out[k]
                dst.write(f"      vertex {p[0]:.9e} {p[1]:.9e} {p[2]:.9e}\n")
                k += 1
            else:
                dst.write(line)
    moved = np.linalg.norm(out - b, axis=1) * a.scale
    print(f"{a.out}: {np.mean(w > 0.99) * 100:.0f} % of vertices fully in region; shift there median "
          f"{np.median(moved[w > 0.99]):.2f} mm, max {moved.max():.2f} mm")


if __name__ == "__main__":
    main()
