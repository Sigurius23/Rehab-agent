"""Post hoc sensitivity: widen the NC04 airway lumen by moving airway-wall vertices DELTA mm out of the fluid
(area-weighted vertex normals). Vertices shared with the dome, back plane or outlet disc stay put.
Writes a binary STL for nc04_patches.py.
    python -I nc04_dilate.py CFD_STL PRINT_STL REGISTER_JSON DELTA_MM OUT_STL"""
import json, sys
import numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from nc04_register import read_stl, tri_props, REC

cfd, prn, regj, delta, out = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5]
reg = json.load(open(regj))
v = read_stl(cfd); c, nr, ar = tri_props(v)
vol = np.einsum('ij,ij->i', v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6
nr = nr * (1.0 if vol > 0 else -1.0)                       # out of the fluid
other = (np.abs(np.linalg.norm(c - np.array(reg['dome_center']), axis=1) - reg['dome_radius']) < 1.0) \
    | ((np.abs(c[:, 0] - 53.0) < 0.05) & (np.abs(nr[:, 0]) > 0.999)) \
    | ((np.abs(c[:, 1] + 36.8) < 0.1) & (np.abs(nr[:, 1]) > 0.999))
vp = read_stl(prn) @ np.array(reg['R']).T + np.array(reg['t'])
lo, hi = vp.reshape(-1, 3).min(0) - 2.0, vp.reshape(-1, 3).max(0) + 2.0
wall = ~other & np.all((c > lo) & (c < hi), axis=1)
uv, inv = np.unique(np.round(v.reshape(-1, 3), 6), axis=0, return_inverse=True)
inv = inv.ravel()
vn = np.zeros_like(uv)
np.add.at(vn, inv, np.repeat(nr * ar[:, None], 3, axis=0))
vn /= np.maximum(np.linalg.norm(vn, axis=1), 1e-12)[:, None]
fixed = np.zeros(len(uv), bool); fixed[inv[np.repeat(~wall, 3)]] = True
move = np.zeros(len(uv), bool); move[inv[np.repeat(wall, 3)]] = True
move &= ~fixed
uv2 = uv + delta * vn * move[:, None]
v2 = uv2[inv].reshape(-1, 3, 3)
rec = np.zeros(len(v2), REC); rec['v'] = v2; rec['n'] = tri_props(v2)[1]
with open(out, 'wb') as f:
    f.write(b'NC04 dilated'.ljust(80, b' ')); f.write(np.uint32(len(rec)).tobytes()); rec.tofile(f)
print('vertices', len(uv), 'moved', int(move.sum()), 'delta', delta)
