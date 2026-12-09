"""Post hoc: compare NC04 port pressures sampled at several probe depths (nc04_probe_depth.py) with Table II.
    python -I nc04_depth_compare.py TABLE_JSON CASE_DIR..."""
import json, os, statistics, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nc04_compare import paper_name

tab = json.load(open(sys.argv[1]))['ports']
for case in sys.argv[2:]:
    meta = json.load(open(f"{case}/probeDepth.json"))
    q = f"{json.load(open(f'{case}/case.json'))['flow_lpm']:g}"
    f = [os.path.join(r, n) for r, _, ns in os.walk(f"{case}/postProcessing/depth") for n in ns if n == 'p'][0]
    row = [l.split() for l in open(f) if l.strip() and not l.startswith('#')][-1]
    vals = -1.2 * np.array([float(x) for x in row[1:]])  # kinematic -> Pa, suction positive
    n = len(meta['ports'])
    print(f"\n{os.path.basename(case)}  Q={q} L/min")
    for i, d in enumerate(meta['depths_mm']):
        sim = dict(zip(meta['ports'], vals[i * n:(i + 1) * n]))
        errs = [v / tab[paper_name(k)]['measured'][q] - 1 for k, v in sim.items()
                if np.isfinite(v) and abs(v) < 1e10 and tab[paper_name(k)]['measured'].get(q)]
        m1, m2 = tab['P1']['measured'][q], tab['P2']['measured'][q]
        print(f"  depth {d:3.1f} mm  P1 {sim['P1']:6.2f} ({100*(sim['P1']/m1-1):+5.1f}%)  P2 {sim['P2']:6.2f} "
              f"({100*(sim['P2']/m2-1):+5.1f}%)  median err {100*statistics.median(errs):+5.1f}%  n={len(errs)}")
