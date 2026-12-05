"""POST HOC (written after seeing t-tissue-nhanes-regional's result): do all 50 fitted shape parameters restore the
individual circumference variation that the 10-parameter bodies lack?

Check 2 showed the 10-parameter SMPL bodies' circumferences follow height and weight almost exactly (r 0.99; spread
beyond height and weight 0.4-1.5 cm against 1.8-6.2 cm in NHANES). The HIT fits store 50 shape parameters. This
re-measures every subject with all 50 (same sites, same code), re-predicts with the same frozen NHANES models, and
recomputes the trunk-share comparison against the same MRI truth (planned boundary). Aggregates only.

    python posthoc_nhanes_50betas.py --models nhanes_models.json --local nhanes_hit_per_subject.json --out <json>
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import os
import pickle
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import circumferences as cf  # noqa: E402
import hit_tools as ht  # noqa: E402
import score_nhanes_hit as sn  # noqa: E402


class Body50(ht.Body):
    def __init__(self, gender, nb=50):
        super().__init__(gender)
        with open(os.path.join(ht.SMPL_DIR, f'SMPL_{gender.upper()}.pkl'), 'rb') as f:
            d = pickle.load(f, encoding='latin1')
        self.shapedirs = np.asarray(d['shapedirs'], dtype=np.float64)[:, :, :nb]
        self.nb = nb

    def verts(self, betas):
        return self.v_template + self.shapedirs @ np.asarray(betas, dtype=np.float64)[:self.nb]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', required=True)
    ap.add_argument('--local', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    M = json.load(open(a.models))['models']
    prev = json.load(open(a.local))
    rng = np.random.default_rng(sn.SEED)
    out = {'analysis': 'post hoc, t-tissue-nhanes-regional: all 50 fitted shape parameters'}
    for gender in ('male', 'female'):
        files = sorted(glob.glob(os.path.join(sn.OFFICIAL, gender, '*', '*.gz')))
        body = Body50(gender)
        rows = []
        for f, old in zip(files, prev[gender]):
            with gzip.open(f, 'rb') as fh:
                d = pickle.load(fh)
            b = np.asarray(d['smpl_dict']['betas'], float)
            m = cf.measure(body, b)
            inputs = {'BMXHT': m['height_cm'], 'BMXWT': m['mass_kg'], 'BMXWAIST': m['waist_cm'],
                      'BMXTHICR': m['thigh_cm'], 'BMXCALF': m['calf_cm'], 'BMXARMC': m['arm_cm']}
            rows.append({'m': m, 'pred': sn.predict(M['9906'][gender], inputs), 'mri': old['mri']['0']})
        g = {'n': len(rows), 'check2_spread_beyond_HW_cm': {}}
        for c, key in (('BMXWAIST', 'waist_cm'), ('BMXTHICR', 'thigh_cm'), ('BMXCALF', 'calf_cm'), ('BMXARMC', 'arm_cm')):
            coef = np.array(M['9906'][gender]['circ_from_HW'][c])
            exp = np.array([coef @ [1, r['m']['height_cm'], r['m']['mass_kg']] for r in rows])
            got = np.array([r['m'][key] for r in rows])
            g['check2_spread_beyond_HW_cm'][key] = {'sd_offset_cm': float((got - exp).std(ddof=1)),
                                                     'mean_offset_cm': float((got - exp).mean()),
                                                     'nhanes_resid_sd_cm': M['9906'][gender]['circ_resid_sd'][c]}
        y = [r['mri']['trunk_share'] for r in rows]
        pc = [r['pred']['CIRC']['trunk_share'] for r in rows]
        ph = [r['pred']['HW']['trunk_share'] for r in rows]
        g['trunk_share'] = {'HW': sn.pearson(ph, y), 'CIRC': sn.pearson(pc, y), 'gain': sn.boot_r_gain(y, pc, ph, rng)}
        for t in ('leg_fat', 'trunk_fat'):
            g[t] = {n: sn.pearson([r['pred'][n][t] for r in rows], [r['mri'][t] for r in rows])['r'] for n in ('HW', 'CIRC')}
        out[gender] = g
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
