"""Step 1b of the tissue animation (any Python with numpy): regional fat and lean from tape measurements.

    python tape_tissue.py --tape tape.json --out tape_tissue.json
    python tape_tissue.py --dxa dxa.json --sex f --height-cm 160 --weight-kg 60 --out dxa_tissue.json

`tape.json` (one measuring session, protocol in docs/tape-measurements.md; personal data, stays out of the repo):

    {"sex": "f", "age": 35, "height_cm": 160.0, "weight_kg": 60.0,
     "waist_cm": 80.1, "thigh_cm": 52.3, "calf_cm": 36.0, "arm_cm": 28.4}

The models are the NHANES 1999-2006 ones frozen for t-tissue-nhanes-regional (validation/results/
tissue_nhanes_models.json): DXA leg and trunk fat and lean (kg) and the trunk share of leg + trunk fat (%),
predicted twice for the same person:
- HW: from height and weight only (what an average person of this sex and size has);
- TAPE: from height, weight and the four circumferences (this person).
The animation keeps HIT's fat layout, which follows body size, and scales the fat layer in each region by
TAPE / HW. What the test showed (plan/nodes/t-tissue-nhanes-regional.md): the tape model explains where fat sits far
better than size alone in held-out NHANES (trunk share R^2 0.20 -> 0.51 men, 0.22 -> 0.65 women), but its
predictions spread people out about a third to half as much as DXA does, so the displayed differences understate
real ones. With a DXA scan instead (the `person dxa` record format, rehabtwin/dxa.py: regions with fat_kg), the
factors are the measured leg and trunk fat over the same size-only prediction: a measurement, not a model. Not tested: tape taken at home by non-examiners, or tape against another DXA/MRI cohort.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
MODELS = os.path.join(REPO, 'validation', 'results', 'tissue_nhanes_models.json')
SITES = {'BMXWAIST': 'waist_cm', 'BMXTHICR': 'thigh_cm', 'BMXCALF': 'calf_cm', 'BMXARMC': 'arm_cm'}
TARGETS = ['leg_fat', 'trunk_fat', 'leg_lean', 'trunk_lean', 'trunk_share']
Z_FLAG = 3.0                     # a circumference this many NHANES residual SDs from the size expectation: re-measure
AGE_RANGE = (20, 69)             # the NHANES training sample


def load_models(path=MODELS):
    return json.load(open(path))['models']['9906']


def predict(tape: dict, models=None) -> dict:
    models = models or load_models()
    gender = {'m': 'male', 'f': 'female'}[tape['sex']]
    M = models[gender]
    x = {'BMXHT': float(tape['height_cm']), 'BMXWT': float(tape['weight_kg'])}
    x.update({c: float(tape[k]) for c, k in SITES.items()})
    pred = {}
    for name, label in (('HW', 'size'), ('CIRC', 'tape')):
        row = np.array([1.0] + [x[c] for c in M['cols'][name]])
        pred[label] = {t: float(row @ np.array(M[name][t])) for t in TARGETS}
    out = {'sex': gender, 'inputs': x, 'kg': pred,
           'fat_factor': {'legs': pred['tape']['leg_fat'] / pred['size']['leg_fat'],
                          'trunk': pred['tape']['trunk_fat'] / pred['size']['trunk_fat']},
           'lean_factor': {'legs': pred['tape']['leg_lean'] / pred['size']['leg_lean'],
                           'trunk': pred['tape']['trunk_lean'] / pred['size']['trunk_lean']},
           'trunk_share_points_vs_size': pred['tape']['trunk_share'] - pred['size']['trunk_share']}
    # each circumference against what NHANES people of this sex, height and weight measure
    z, warn = {}, []
    for c, k in SITES.items():
        coef = np.array(M['circ_from_HW'][c])
        exp = float(coef @ [1, x['BMXHT'], x['BMXWT']])
        z[k] = {'measured': x[c], 'expected_for_size': exp, 'z': (x[c] - exp) / M['circ_resid_sd'][c]}
        if abs(z[k]['z']) > Z_FLAG:
            warn.append(f'{k} is {z[k]["z"]:+.1f} SD from people of this size: check the measurement')
    age = tape.get('age')
    if age is not None and not AGE_RANGE[0] <= age <= AGE_RANGE[1]:
        warn.append(f'age {age} is outside the NHANES training ages {AGE_RANGE}')
    if any(v <= 0 for v in pred['size'].values()) or any(v <= 0 for v in pred['tape'].values()):
        warn.append('a predicted amount is not positive: inputs are outside the model range')
    out['circumference_vs_size'] = z
    out['warnings'] = warn
    out['source'] = 'tape'
    out['label'] = 'estimated from tape measurements'
    out['caveat'] = ('NHANES model, held-out R^2 for the trunk share 0.51 (men) / 0.65 (women); predictions spread '
                     'people 0.33-0.46 times as much as DXA, so differences shown are smaller than real ones')
    return out


def from_dxa(dxa: dict, sex: str, height_cm: float, weight_kg: float, models=None) -> dict:
    """Factors from a measured DXA scan against the size-only NHANES prediction for this sex, height and weight."""
    models = models or load_models()
    gender = {'m': 'male', 'f': 'female'}[sex]
    M = models[gender]
    row = np.array([1.0, float(height_cm), float(weight_kg)])
    size = {t: float(row @ np.array(M['HW'][t])) for t in TARGETS}
    r = dxa['regions']
    meas = {'leg_fat': r['left_leg']['fat_kg'] + r['right_leg']['fat_kg'], 'trunk_fat': r['trunk']['fat_kg'],
            'leg_lean': r['left_leg']['lean_kg'] + r['right_leg']['lean_kg'], 'trunk_lean': r['trunk']['lean_kg']}
    meas['trunk_share'] = 100 * meas['trunk_fat'] / (meas['trunk_fat'] + meas['leg_fat'])
    return {'sex': gender, 'inputs': {'BMXHT': float(height_cm), 'BMXWT': float(weight_kg)},
            'kg': {'size': size, 'dxa': meas},
            'fat_factor': {'legs': meas['leg_fat'] / size['leg_fat'], 'trunk': meas['trunk_fat'] / size['trunk_fat']},
            'lean_factor': {'legs': meas['leg_lean'] / size['leg_lean'],
                            'trunk': meas['trunk_lean'] / size['trunk_lean']},
            'trunk_share_points_vs_size': meas['trunk_share'] - size['trunk_share'],
            'warnings': [], 'source': 'dxa', 'label': f"measured (DXA, {dxa.get('date', 'date not given')})",
            'caveat': 'measured regional fat; DXA trunk fat includes visceral fat, the animation shows it on the '
                      'subcutaneous layer'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tape')
    ap.add_argument('--dxa')
    ap.add_argument('--sex', choices=['m', 'f'])
    ap.add_argument('--height-cm', type=float)
    ap.add_argument('--weight-kg', type=float)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    if bool(a.tape) == bool(a.dxa):
        raise SystemExit('give --tape or --dxa')
    if a.dxa:
        if None in (a.sex, a.height_cm, a.weight_kg):
            raise SystemExit('--dxa needs --sex, --height-cm and --weight-kg')
        res = from_dxa(json.load(open(a.dxa)), a.sex, a.height_cm, a.weight_kg)
    else:
        res = predict(json.load(open(a.tape)))
    json.dump(res, open(a.out, 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('fat_factor', 'lean_factor', 'trunk_share_points_vs_size', 'warnings')},
                     indent=1))


if __name__ == '__main__':
    main()
