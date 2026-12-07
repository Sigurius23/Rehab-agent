"""Verification geometry: a straight circular pipe as an ASCII STL with WALL, INLET, OUTLET solids (metres)."""
import argparse
import numpy as np


def tri(f, a, b, c):
    n = np.cross(b - a, c - a); n = n / (np.linalg.norm(n) or 1)
    f.write(f"  facet normal {n[0]:e} {n[1]:e} {n[2]:e}\n    outer loop\n" +
            "".join(f"      vertex {p[0]:.9e} {p[1]:.9e} {p[2]:.9e}\n" for p in (a, b, c)) + "    endloop\n  endfacet\n")


ap = argparse.ArgumentParser()
ap.add_argument("--d-mm", type=float, default=10.0)
ap.add_argument("--l-mm", type=float, default=300.0)
ap.add_argument("--n", type=int, default=96)
ap.add_argument("--out", required=True)
a = ap.parse_args()
r, L = a.d_mm / 2000, a.l_mm / 1000
th = np.linspace(0, 2 * np.pi, a.n, endpoint=False)
ring = lambda z: [np.array([r * np.cos(t), r * np.sin(t), z]) for t in th]
nz = 60
zs = np.linspace(0, L, nz + 1)
with open(a.out, "w") as f:
    f.write("solid WALL\n")
    for i in range(nz):
        r0, r1 = ring(zs[i]), ring(zs[i + 1])
        for k in range(a.n):
            k2 = (k + 1) % a.n
            tri(f, r0[k], r1[k], r1[k2]); tri(f, r0[k], r1[k2], r0[k2])
    f.write("endsolid WALL\n")
    for name, z, flip in (("INLET", 0.0, True), ("OUTLET", L, False)):
        f.write(f"solid {name}\n")
        cr, c0 = ring(z), np.array([0, 0, z])
        for k in range(a.n):
            k2 = (k + 1) % a.n
            tri(f, c0, cr[k2], cr[k]) if flip else tri(f, c0, cr[k], cr[k2])
        f.write(f"endsolid {name}\n")
print(a.out)
