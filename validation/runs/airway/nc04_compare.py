"""Compare NC04 OpenFOAM port probes with the replica measurements (van Strien 2021 Table II).

Reads the probe file of each case (kinematic p -> Pa with rho 1.2), maps our port names to the paper's
(our z > 0 = patient left: inferred post hoc from the port pressure pattern, e.g. F1 1.5 Pa vs 1.47 / 5.84),
and prints per-port differences plus the median absolute error and P1/P2.

Usage: python -I nc04_compare.py PATCHES_JSON TABLE_JSON CASE_DIR [CASE_DIR ...]
"""
import json, os, statistics, sys


def probe_last(case):
    f = os.path.join(case, 'postProcessing', 'ports', '0', 'p')
    rows = [l.split() for l in open(f) if l.strip() and not l.startswith('#')]
    return [-1.2 * float(v) for v in rows[-1][1:]]


def paper_name(ours):
    if ours in ('P1', 'P2'):
        return ours
    side, kind = ours.split('-')
    return f"{kind} {'Left' if side == 'R' else 'Right'}"


def main(patches, table, *cases):
    ports = json.load(open(patches))['ports']
    tab = json.load(open(table))['ports']
    for case in cases:
        cj = json.load(open(os.path.join(case, 'case.json')))
        q = f"{cj['flow_lpm']:g}"
        sim = dict(zip((p['name'] for p in ports), probe_last(case)))
        errs, line = [], []
        for ours, v in sim.items():
            m = tab[paper_name(ours)]['measured'].get(q)
            if m:
                errs.append(v / m - 1)
                line.append(f"{paper_name(ours)}: {v:.2f} vs {m:.2f} ({100 * (v / m - 1):+.0f}%)")
        p1, p2 = sim['P1'], sim['P2']
        m1, m2 = tab['P1']['measured'][q], tab['P2']['measured'][q]
        print(f"\n{os.path.basename(case)}  Q={q} L/min  P1 {p1:.2f} vs {m1} ({100 * (p1 / m1 - 1):+.1f}%)  "
              f"P2 {p2:.2f} vs {m2} ({100 * (p2 / m2 - 1):+.1f}%)  median |err| {100 * statistics.median(map(abs, errs)):.1f}%  "
              f"median err {100 * statistics.median(errs):+.1f}%")
        print('  ' + '; '.join(line))


if __name__ == '__main__':
    main(*sys.argv[1:])
