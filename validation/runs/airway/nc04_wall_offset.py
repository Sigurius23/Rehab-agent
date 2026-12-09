"""Post hoc: how far does the printed NC04 replica's lumen wall sit from the CFD surface?

For every CFD airway-wall triangle (inside the registered print box, not dome/back/face) this finds the nearest point
on the registered print surface and takes the offset along the CFD normal pointing out of the fluid
(+ = replica lumen wider). Local lumen half-width comes from a shrinking-ball medial-axis estimate on the CFD wall.
Offsets are reported overall and by half-width band, since a slit's laminar pressure drop scales ~ width^-3.
    python -I nc04_wall_offset.py CFD_STL PRINT_STL REGISTER_JSON PATCHES_JSON OUT_JSON"""
import json, sys
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from nc04_register import read_stl, tri_props, sample

cfd, prn, reg, pat, out = sys.argv[1:6]
rng = np.random.default_rng(1)
vc = read_stl(cfd); c, n, a = tri_props(vc)
# orientation: signed volume of the whole CFD surface (closed: dome + back + face + airway + outlet)
vol = np.einsum('ij,ij->i', vc[:, 0], np.cross(vc[:, 1], vc[:, 2])).sum() / 6
sgn = 1.0 if vol > 0 else -1.0          # positive volume -> stored normals point out of the fluid
n = n * sgn
R = json.load(open(reg)); Rm, t = np.array(R['R']), np.array(R['t'])
dome = np.abs(np.linalg.norm(c - np.array(R['dome_center']), axis=1) - R['dome_radius']) < 1.0
lo, hi = np.array(json.load(open(pat))['airway_box_mm'])
wall = ~dome & ~(np.abs(c[:, 0] - 53.0) < 0.05) & np.all((c > lo) & (c < hi), axis=1) & (c[:, 0] > 5)
print('signed volume mm3', round(vol), 'wall tris', wall.sum(), flush=True)
vp = read_stl(prn); _, _, ap = tri_props(vp)
P = sample(vp, ap, 3_000_000, rng) @ Rm.T + t
d, j = cKDTree(P).query(c[wall])
off = np.einsum('ij,ij->i', P[j] - c[wall], n[wall])
# shrinking ball (inward) on CFD wall points for local half-width
W = c[wall]; Nn = -n[wall]; tw = cKDTree(W)
r = np.full(len(W), 8.0)
for _ in range(30):
    x = W + r[:, None] * Nn
    dist, q = tw.query(x, k=2)
    qq = np.where(q[:, 0] == np.arange(len(W)), q[:, 1], q[:, 0])
    v = W - W[qq]
    den = 2 * np.einsum('ij,ij->i', v, -Nn)
    rn = np.where(den > 1e-9, np.einsum('ij,ij->i', v, v) / np.maximum(den, 1e-9), r)
    rn = np.clip(rn, 0.01, r)
    if np.allclose(rn, r, atol=1e-4): break
    r = rn
ok = d < 1.0                                  # nearest print point is the lumen wall, not the outer shell
aw = a[wall]
res = dict(n_wall=int(wall.sum()), frac_matched=float(ok.mean()),
           offset_mm_area_mean=float(np.average(off[ok], weights=aw[ok])),
           offset_mm_quantiles={q: float(np.quantile(off[ok], q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)}, bands=[])
for b0, b1 in [(0, 0.75), (0.75, 1.5), (1.5, 3), (3, 99)]:
    m = ok & (r >= b0) & (r < b1)
    if m.sum():
        res['bands'].append(dict(halfwidth_mm=[b0, b1], area_frac=float(aw[m].sum() / aw[ok].sum()),
                                 offset_mean=float(np.average(off[m], weights=aw[m])),
                                 offset_median=float(np.median(off[m]))))
json.dump(res, open(out, 'w'), indent=1); print(json.dumps(res, indent=1))
