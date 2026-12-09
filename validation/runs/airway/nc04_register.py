"""Register the van Strien NC04 print model onto the CFD surface.

Reads two binary STLs (untrusted data; numpy only), finds the rigid
transform print -> CFD with a coarse orientation search followed by
trimmed ICP, and writes the transform plus residuals as JSON.

Usage: python -I nc04_register.py CFD_STL PRINT_STL OUT_JSON
"""
import itertools, json, sys
import numpy as np
from scipy.spatial import cKDTree

REC = np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])


def read_stl(path):
    d = np.fromfile(path, dtype=np.uint8)
    n = int(np.frombuffer(d[80:84], np.uint32)[0])
    if 84 + 50 * n != d.size:
        raise ValueError(f'{path}: not a clean binary STL')
    return np.frombuffer(d[84:84 + 50 * n], REC)['v'].astype(float)


def tri_props(v):
    c = v.mean(1)
    nr = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    a = np.linalg.norm(nr, axis=1) / 2
    return c, nr / np.maximum(2 * a, 1e-12)[:, None], a


def sample(v, a, n, rng):
    i = rng.choice(len(v), n, p=a / a.sum())
    r1, r2 = rng.random(n), rng.random(n)
    s = np.sqrt(r1)
    w = np.c_[1 - s, s * (1 - r2), s * r2]
    return (v[i] * w[:, :, None]).sum(1)


def rotations24():
    out = []
    for p in itertools.permutations(range(3)):
        for s in itertools.product((1, -1), repeat=3):
            R = np.zeros((3, 3))
            R[range(3), p] = s
            if np.linalg.det(R) > 0:
                out.append(R)
    return out


def kabsch(P, Q):
    pc, qc = P.mean(0), Q.mean(0)
    U, _, Vt = np.linalg.svd((P - pc).T @ (Q - qc))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    return R, qc - R @ pc


def icp(src, tree, tgt, R, t, keep=0.6, iters=60):
    for _ in range(iters):
        x = src @ R.T + t
        d, j = tree.query(x)
        m = d <= np.quantile(d, keep)
        R, t = kabsch(src[m], tgt[j[m]])
    d, _ = tree.query(src @ R.T + t)
    return R, t, d


def main(cfd_path, print_path, out_path):
    rng = np.random.default_rng(0)
    vc = read_stl(cfd_path)
    cc, _, ac = tri_props(vc)
    # drop the room-air hemisphere and the flat back plane (not printed)
    A = np.c_[2 * cc[cc[:, 0] < -30], np.ones((cc[:, 0] < -30).sum())]
    s = np.linalg.lstsq(A, (cc[cc[:, 0] < -30] ** 2).sum(1), rcond=None)[0]
    ctr, Rs = s[:3], np.sqrt(s[3] + s[:3] @ s[:3])
    dome = np.abs(np.linalg.norm(cc - ctr, axis=1) - Rs) < 1.0
    keep = ~dome & ~(np.abs(cc[:, 0] - 53.0) < 0.05)
    tgt = sample(vc[keep], ac[keep], 400000, rng)
    tree = cKDTree(tgt)
    vp = read_stl(print_path)
    _, _, ap = tri_props(vp)
    src = sample(vp, ap, 6000, rng)
    # coarse search: 24 axis rotations x translation grid, scored by trimmed mean distance
    starts = []
    pc = src.mean(0)
    for R in rotations24():
        base = tgt.mean(0) - R @ pc
        for off in itertools.product(np.arange(-40, 41, 10), repeat=3):
            t = base + np.array(off)
            d, _ = tree.query(src[::6] @ R.T + t)
            starts.append((np.sort(d)[: len(d) * 6 // 10].mean(), R, t))
    starts.sort(key=lambda z: z[0])
    best = None
    for _, R, t in starts[:40]:
        R2, t2, d = icp(src, tree, tgt, R, t)
        score = np.median(d)
        if best is None or score < best[0]:
            best = (score, R2, t2, d)
    score, R, t, d = best
    # refine with more points
    src2 = sample(vp, ap, 40000, rng)
    R, t, d = icp(src2, tree, tgt, R, t, keep=0.6, iters=40)
    res = dict(R=R.tolist(), t=t.tolist(), det=float(np.linalg.det(R)),
               dist_mm_quantiles={q: float(np.quantile(d, q)) for q in (0.1, 0.25, 0.5, 0.6, 0.75, 0.9)},
               dome_center=ctr.tolist(), dome_radius=float(Rs))
    json.dump(res, open(out_path, 'w'), indent=1)
    print(json.dumps(res['dist_mm_quantiles']), res['det'])


if __name__ == '__main__':
    main(*sys.argv[1:4])
