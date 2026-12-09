"""Find the pressure-port tubes of the NC04 print model in the CFD frame.

After nc04_register.py, print-model surface points farther than the
1 mm shell from the CFD surface belong to the protruding port tubes.
They are clustered; for each tube the end that touches the airway wall
gives the port location on the CFD surface.

Usage: python -I nc04_ports.py CFD_STL PRINT_STL REGISTER_JSON OUT_JSON
"""
import json, sys
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from nc04_register import read_stl, tri_props, sample


def main(cfd_path, print_path, reg_path, out_path, thresh=1.6):
    rng = np.random.default_rng(1)
    reg = json.load(open(reg_path))
    R, t = np.array(reg['R']), np.array(reg['t'])
    vc = read_stl(cfd_path)
    cc, nc, ac = tri_props(vc)
    tree_c = cKDTree(cc)
    vp = read_stl(print_path) @ R.T + t
    _, _, ap = tri_props(vp)
    p = sample(vp, ap, 300000, rng)
    d, _ = tree_c.query(p)
    out = p[d > thresh]
    g = cKDTree(out).sparse_distance_matrix(cKDTree(out), 0.8, output_type='coo_matrix')
    k, lab = connected_components(g, directed=False)
    ports = []
    for i in range(k):
        q = out[lab == i]
        if len(q) < 200:
            continue
        dq, _ = tree_c.query(q)
        u = np.linalg.svd(q - q.mean(0), full_matrices=False)[2][0]
        base = q[dq <= np.quantile(dq, 0.05)].mean(0)
        far = q[dq >= np.quantile(dq, 0.95)].mean(0)
        _, j = tree_c.query(base)
        ports.append(dict(n_points=int(len(q)), length_mm=float(np.ptp((q - q.mean(0)) @ u)),
                          wall_point=cc[j].tolist(), base=base.tolist(), tip=far.tolist(),
                          axis=(far - base).tolist() and ((far - base) / np.linalg.norm(far - base)).tolist()))
    ports.sort(key=lambda z: z['wall_point'][0])
    json.dump(dict(threshold_mm=thresh, ports=ports), open(out_path, 'w'), indent=1)
    for i, z in enumerate(ports):
        print(i, z['n_points'], round(z['length_mm'], 1), np.round(z['wall_point'], 1), np.round(z['axis'], 2))


if __name__ == '__main__':
    main(*sys.argv[1:5])
