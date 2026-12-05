"""Body circumferences on a standing (zero-pose) SMPL body, by the protocol in plan/nodes/t-tissue-nhanes-regional.md.

Each site is a plane cut of the mesh; the circumference is the perimeter of the convex hull of the cut points that
belong to the measured body part (a tape bridges hollows). Joints are SMPL's regressed joints (0 pelvis, 2 right hip,
3 spine1, 5 right knee, 8 right ankle, 17 right shoulder, 19 right elbow), not anatomical landmarks.

- waist: horizontal cut at 60 % of the way from joint 0 to joint 3 (NHANES: just above the iliac crest);
- thigh: right leg, cut perpendicular to hip→knee at its midpoint (NHANES: mid-thigh);
- calf: right shank, largest perimeter of cuts perpendicular to knee→ankle, 5 mm steps (NHANES: maximal calf);
- arm: right upper arm, cut perpendicular to shoulder→elbow at its midpoint (NHANES: mid-upper-arm).
Height = standing height; mass = volume × 1000 kg/m^3. All lengths in cm, mass in kg.

    python circumferences.py --selftest     # synthetic SMPL bodies only
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
from scipy.spatial import ConvexHull

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hit_tools as ht  # noqa: E402

UP = np.array([0.0, 1.0, 0.0])          # SMPL's standing body: y up


def _plane_basis(n):
    n = n / np.linalg.norm(n)
    a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 0, 1.0])
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    return n, u, np.cross(n, u)


def section_points(v, f, origin, normal):
    """Points where the mesh's edges cross the plane."""
    n = normal / np.linalg.norm(normal)
    d = (v - origin) @ n
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    da, db = d[e[:, 0]], d[e[:, 1]]
    cross = (da * db) < 0
    e, da, db = e[cross], da[cross], db[cross]
    t = (da / (da - db))[:, None]
    return v[e[:, 0]] + t * (v[e[:, 1]] - v[e[:, 0]])


def hull_perimeter(points3, origin, normal, keep=None):
    n, u, w = _plane_basis(normal)
    p = points3 if keep is None else points3[keep(points3)]
    if len(p) < 3:
        return float('nan')
    q = np.column_stack([(p - origin) @ u, (p - origin) @ w])
    h = ConvexHull(q)
    pts = q[h.vertices]
    return float(np.linalg.norm(pts - np.roll(pts, 1, axis=0), axis=1).sum())


def _near_segment(a, b, radius):
    """Keep points within `radius` of the line through a and b (perpendicular distance)."""
    ax = (b - a) / np.linalg.norm(b - a)

    def keep(p):
        r = (p - a) - np.outer((p - a) @ ax, ax)
        return np.linalg.norm(r, axis=1) < radius
    return keep


def measure(body: ht.Body, betas) -> dict:
    v = body.verts(betas)
    f = body.faces
    J = body.J_regressor @ v
    out = {}
    out['height_cm'] = 100 * float(v[:, 1].max() - v[:, 1].min())
    out['mass_kg'] = ht.mesh_volume(v, f) * 1000.0
    # waist: horizontal; only the trunk is cut at this level in the standing pose (arms are out to the sides)
    o = J[0] + 0.6 * (J[3] - J[0])
    pts = section_points(v, f, o, UP)
    out['waist_cm'] = 100 * hull_perimeter(pts, o, UP, keep=lambda p: np.abs(p[:, 0] - o[0]) < 0.30)
    # thigh: right leg only (closer to the right hip-knee axis than to the left one)
    hip_r, knee_r, ank_r = J[2], J[5], J[8]
    hip_l, knee_l = J[1], J[4]
    ax = knee_r - hip_r
    o = hip_r + 0.5 * ax
    pts = section_points(v, f, o, ax)

    def right_leg(p, a=hip_r, b=knee_r, c=hip_l, d=knee_l):
        def dist(p, s, e):
            t = (e - s) / np.linalg.norm(e - s)
            r = (p - s) - np.outer((p - s) @ t, t)
            return np.linalg.norm(r, axis=1)
        return dist(p, a, b) < dist(p, c, d)
    out['thigh_cm'] = 100 * hull_perimeter(pts, o, ax, keep=right_leg)
    # calf: largest perimeter between knee and ankle, right shank only
    ax = ank_r - knee_r
    best = 0.0
    for s in np.arange(0.05, 0.95, 0.005 / np.linalg.norm(ax)):
        o = knee_r + s * ax
        pts = section_points(v, f, o, ax)
        val = hull_perimeter(pts, o, ax, keep=_near_segment(knee_r, ank_r, 0.10))
        if np.isfinite(val):
            best = max(best, val)
    out['calf_cm'] = 100 * best
    # arm: right upper arm
    sh, el = J[17], J[19]
    ax = el - sh
    o = sh + 0.5 * ax
    pts = section_points(v, f, o, ax)
    out['arm_cm'] = 100 * hull_perimeter(pts, o, ax, keep=_near_segment(sh, el, 0.10))
    return out


def selftest():
    """Synthetic bodies only: plausible values, and circumferences grow with the first shape parameter (size)."""
    rng = np.random.default_rng(1)
    for g in ('male', 'female'):
        b = ht.Body(g)
        mean = measure(b, np.zeros(10))
        print(g, 'average body', {k: round(x, 1) for k, x in mean.items()})
        rows = [measure(b, rng.normal(0, 1, 10)) for _ in range(20)]
        arr = {k: np.array([r[k] for r in rows]) for k in mean}
        print(g, '20 random bodies: range', {k: (round(a.min(), 1), round(a.max(), 1)) for k, a in arr.items()})
        print(g, 'corr with mass', {k: round(float(np.corrcoef(a, arr['mass_kg'])[0, 1]), 2) for k, a in arr.items()
                                     if k.endswith('_cm') and k != 'height_cm'})


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    if ap.parse_args().selftest:
        selftest()
