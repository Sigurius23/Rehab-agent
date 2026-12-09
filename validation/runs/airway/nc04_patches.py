"""Label the van Strien NC04 CFD surface for OpenFOAM and list port probes.

Regions written to an ASCII multi-solid STL (mm):
  INLET   room-air hemisphere (fitted sphere), ambient total pressure as in the paper
  BACK    flat base plane of the room (x = 53 mm), no-slip
  OUTLET  nasopharynx extension outlet disc (0.575 cm^2 in the paper)
  WALL    airway wall: wall triangles inside the registered print model's box
  FACE    remaining skin, no-slip, refined less
Probe points: each port's wall point moved 0.5 mm into the airway (against
the tube axis). Ports are named by position: posterior pair P1 (upper) and
P2 (lower, towards the nasopharynx); floor F and lateral L per side.

Usage: python -I nc04_patches.py CFD_STL PRINT_STL REGISTER_JSON PORTS_JSON OUT_STL OUT_JSON
"""
import json, sys
import numpy as np
from nc04_register import read_stl, tri_props


def main(cfd, prn, regj, portj, out_stl, out_json):
    reg, ports = json.load(open(regj)), json.load(open(portj))['ports']
    v = read_stl(cfd)
    c, nr, ar = tri_props(v)
    ctr, R = np.array(reg['dome_center']), reg['dome_radius']
    lab = np.full(len(v), 'FACE', dtype=object)
    lab[np.abs(np.linalg.norm(c - ctr, axis=1) - R) < 1.0] = 'INLET'
    lab[(np.abs(c[:, 0] - 53.0) < 0.05) & (np.abs(nr[:, 0]) > 0.999)] = 'BACK'
    lab[(np.abs(c[:, 1] + 36.8) < 0.1) & (np.abs(nr[:, 1]) > 0.999)] = 'OUTLET'
    vp = read_stl(prn) @ np.array(reg['R']).T + np.array(reg['t'])
    lo, hi = vp.reshape(-1, 3).min(0) - 2.0, vp.reshape(-1, 3).max(0) + 2.0
    inbox = np.all((c > lo) & (c < hi), axis=1)
    lab[(lab == 'FACE') & inbox] = 'WALL'
    areas = {k: float(ar[lab == k].sum()) for k in ('INLET', 'BACK', 'OUTLET', 'WALL', 'FACE')}
    with open(out_stl, 'w') as f:
        for k in areas:
            f.write(f'solid {k}\n')
            for t, n in zip(v[lab == k], nr[lab == k]):
                f.write(f' facet normal {n[0]:.6e} {n[1]:.6e} {n[2]:.6e}\n  outer loop\n')
                for p in t:
                    f.write(f'   vertex {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n')
                f.write('  endloop\n endfacet\n')
            f.write(f'endsolid {k}\n')
    # name ports
    named = []
    for z in ports:
        w, ax = np.array(z['wall_point']), np.array(z['axis'])
        kind = 'P' if abs(ax[0]) > 0.7 else ('F' if ax[1] < -0.7 else 'L')
        named.append(dict(kind=kind, side='R' if w[2] > 0 else 'L', wall_point=w.tolist(),
                          probe=(w - 0.5 * ax).tolist(), axis=ax.tolist()))
    post = sorted([p for p in named if p['kind'] == 'P'], key=lambda p: -p['wall_point'][1])
    for i, p in enumerate(post):
        p['name'] = f'P{i + 1}'
    for kind in 'FL':
        for side in 'LR':
            grp = sorted([p for p in named if p['kind'] == kind and p['side'] == side], key=lambda p: p['wall_point'][0])
            for i, p in enumerate(grp):
                p['name'] = f'{side}-{kind}{i + 1}'
    out = dict(areas_mm2=areas, airway_box_mm=[lo.tolist(), hi.tolist()],
               outlet_centre_mm=c[lab == 'OUTLET'].mean(0).tolist(), ports=named,
               note='side L/R = sign of z in the CFD frame; not checked against the paper figure')
    json.dump(out, open(out_json, 'w'), indent=1)
    print(json.dumps(areas), np.round(lo, 1), np.round(hi, 1))
    for p in named:
        print(p['name'], np.round(p['probe'], 2))


if __name__ == '__main__':
    main(*sys.argv[1:7])
