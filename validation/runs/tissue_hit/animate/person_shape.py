"""Step 0 of the tissue animation (HIT environment): the person's body shape.

    python person_shape.py --seq skel_seq.npz --sex f --height 1.60 --mass 60 --out person.json

HSMR's shape (median over the valid frames, SMPL-male space) -> the person's sex (converted for women) -> held to
the measured height and mass (volume = mass / 1000 kg/m^3), as in t-tissue-hit-mri check 4.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import hit_tools as ht  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seq', required=True)
    ap.add_argument('--sex', required=True, choices=['m', 'f'])
    ap.add_argument('--height', type=float, required=True, help='m')
    ap.add_argument('--mass', type=float, required=True, help='kg')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    d = np.load(a.seq)
    b_male = np.asarray(json.loads(str(d['meta_json']))['betas_median'], dtype=np.float64)
    gender = 'female' if a.sex == 'f' else 'male'
    male = ht.Body('male')
    rec = {'gender': gender, 'height_m': a.height, 'mass_kg': a.mass, 'density': 1000.0,
           'betas_hsmr_male': b_male.tolist(), 'source': os.path.abspath(a.seq)}
    if gender == 'female':
        female = ht.Body('female')
        b, rms = ht.male_to_female(b_male, male, female)
        rec['conversion_rms_mm'] = 1000 * rms
        body = female
    else:
        b, body = b_male, male
    bh, fit = ht.fit_height_volume(body, a.height, a.mass / 1000.0, start=b)
    rec['betas'] = bh.tolist()
    rec['fit'] = fit
    json.dump(rec, open(a.out, 'w'), indent=1)
    print(json.dumps({k: rec[k] for k in ('gender', 'fit')}), 'conversion', rec.get('conversion_rms_mm'))


if __name__ == '__main__':
    main()
