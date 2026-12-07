"""Cross-sectional area of an airway surface along one axis (what acoustic rhinometry measures), and its bottlenecks.

    python sections.py airway.stl --axis z --step-mm 0.5 --scale 1.0 --out sections.json

Slices the closed surface with planes perpendicular to the axis; the area of the slice's closed loops is the airway
cross-section at that position. The smallest sections between the inlet and outlet caps are the bottlenecks.
Coronal slices follow the main passage; where the airway turns (the nostril, the nasopharynx) a slice cuts it
obliquely and overstates the area, so those ends are reported but not used for the minimum.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import trimesh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stl")
    ap.add_argument("--axis", default="z")
    ap.add_argument("--step-mm", type=float, default=0.5)
    ap.add_argument("--scale", type=float, default=1.0, help="surface units to mm")
    ap.add_argument("--trim-mm", type=float, default=8.0, help="ignore this much at each end for the minimum")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m = trimesh.load(a.stl, force="mesh")
    m.apply_scale(a.scale)
    ax = "xyz".index(a.axis)
    normal = np.eye(3)[ax]
    lo, hi = m.bounds[0][ax], m.bounds[1][ax]
    rows = []
    for s in np.arange(lo + 0.25, hi - 0.25, a.step_mm):
        origin = np.zeros(3)
        origin[ax] = s
        sec = m.section(plane_origin=origin, plane_normal=normal)
        area, loops, perim = 0.0, 0, 0.0
        if sec is not None:
            planar, _ = sec.to_planar()
            for loop in planar.discrete:                      # closed outline loops; shoelace area (no shapely)
                x, y = loop[:, 0], loop[:, 1]
                area += 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
                perim += float(np.sum(np.linalg.norm(np.diff(loop, axis=0), axis=1)))
                loops += 1
        rows.append({"pos_mm": float(s), "area_mm2": float(area), "perimeter_mm": perim, "loops": loops})
    inner = [r for r in rows if lo + a.trim_mm <= r["pos_mm"] <= hi - a.trim_mm and r["area_mm2"] > 0]
    best = sorted(inner, key=lambda r: r["area_mm2"])[:5]
    res = {"axis": a.axis, "step_mm": a.step_mm, "rows": rows, "bottlenecks": best,
           "min_area_mm2": best[0]["area_mm2"] if best else None, "min_at_mm": best[0]["pos_mm"] if best else None}
    json.dump(res, open(a.out, "w"), indent=1)
    print(f"{len(rows)} sections; smallest (excluding {a.trim_mm} mm ends): " +
          ", ".join(f'{r["area_mm2"]:.1f} mm2 at {a.axis}={r["pos_mm"]:.1f} mm' for r in best[:3]))


if __name__ == "__main__":
    main()
