"""t-tissue-nhanes-regional, checks 2 and 3: the NHANES models on all 398 HIT MRI subjects.

    python score_nhanes_hit.py --models nhanes_models.json --out <json> [--local <per-subject json>]

Inputs per subject: the standing SMPL body of the subject's sex and first 10 shape parameters, measured with
`circumferences.py` (frozen in 913b957 before this script saw any subject). MRI truth: the official HIT release
(`hit_dataset_v1.0.zip`, Max Planck licence), all splits, scan stored as (rows, columns, slices). Regions as
`t-tissue-hit-mri` (legs below the mean hip-joint level, trunk to the mean shoulder-joint level, from the posed fit's
joints), boundary also moved 5 cm down and up. Fat = (subcutaneous + visceral) × 0.9 kg/L; lean = lean tissue ×
1.06 kg/L. Output for the repository: aggregates only.

Hip (reported only, for the waist + hip model): the largest horizontal perimeter, both legs together, between 15 cm
below and 5 cm above the pelvis joint (NHANES: maximum extension of the buttocks). Defined here, after the freeze of
`circumferences.py`, because the hip model is reported only.
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import os
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import circumferences as cf  # noqa: E402
import hit_tools as ht  # noqa: E402

OFFICIAL = os.path.join(ht.DATA, 'dataset', 'official', 'repackaged')
MRI = {1: 'lean', 2: 'fat', 3: 'fat', 4: 'bone'}       # LT, AT, VAT (fat here, as DXA counts it), BONE
TARGETS = ['leg_fat', 'trunk_fat', 'leg_lean', 'trunk_lean', 'trunk_share']
SHIFTS_CM = (0, -5, 5)
SEED = 20261205
N_BOOT = 2000


def hip_cm(body, betas):
    v = body.verts(betas)
    J = body.J_regressor @ v
    best = 0.0
    for dy in np.arange(-0.15, 0.05, 0.005):
        o = J[0] + np.array([0, dy, 0])
        pts = cf.section_points(v, body.faces, o, cf.UP)
        p = cf.hull_perimeter(pts, o, cf.UP, keep=lambda q: np.abs(q[:, 0] - o[0]) < 0.30)
        if np.isfinite(p):
            best = max(best, p)
    return 100 * best


def mri_truth(d, joints, shift_m):
    seg = np.asarray(d['mri_seg'])
    res, cen = np.asarray(d['resolution']), np.asarray(d['center'])
    idx = np.argwhere(seg > 0)
    s = idx[:, 2].clip(0, len(res) - 1)
    pts = (idx - cen[s]) * res[s] - np.asarray(d['smpl_dict']['trans'])
    cell_l = np.prod(res[s], axis=1) * 1000.0
    hip, axis, top = ht.region_axis(joints)
    a = (pts - hip) @ axis
    lab = seg[idx[:, 0], idx[:, 1], idx[:, 2]]
    out = {}
    for name, m in (('leg', a < shift_m), ('trunk', (a >= shift_m) & (a < top))):
        fat = cell_l[m & np.isin(lab, [2, 3])].sum() * 0.9
        lean = cell_l[m & (lab == 1)].sum() * 1.06
        out[f'{name}_fat'], out[f'{name}_lean'] = float(fat), float(lean)
    out['trunk_share'] = 100 * out['trunk_fat'] / (out['trunk_fat'] + out['leg_fat'])
    return out


def predict(model, inputs):
    out = {}
    for name in model['cols']:
        x = np.array([1.0] + [inputs[c] for c in model['cols'][name]])
        out[name] = {t: float(x @ np.array(model[name][t])) for t in TARGETS}
    return out


def pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    r = float(np.corrcoef(x, y)[0, 1])
    z, se = np.arctanh(r), 1 / np.sqrt(len(x) - 3)
    return {'r': r, 'ci95': [float(np.tanh(z - 1.96 * se)), float(np.tanh(z + 1.96 * se))], 'n': len(x)}


def boot_r_gain(y, pa, pb, rng):
    y, pa, pb = map(np.asarray, (y, pa, pb))
    g = []
    for _ in range(N_BOOT):
        i = rng.integers(0, len(y), len(y))
        g.append(np.corrcoef(pa[i], y[i])[0, 1] - np.corrcoef(pb[i], y[i])[0, 1])
    return {'gain': float(np.corrcoef(pa, y)[0, 1] - np.corrcoef(pb, y)[0, 1]),
            'ci95': [float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5))]}


def agreement(pred, truth):
    pred, truth = np.asarray(pred, float), np.asarray(truth, float)
    slope, icpt = np.polyfit(pred, truth, 1)
    diff = pred - truth
    return {'calibration_slope': float(slope), 'calibration_intercept': float(icpt),
            'calibration_in_the_large': float(truth.mean() - pred.mean()),
            'bias': float(diff.mean()), 'loa95': [float(diff.mean() - 1.96 * diff.std(ddof=1)),
                                                 float(diff.mean() + 1.96 * diff.std(ddof=1))],
            'sd_ratio_pred_over_truth': float(pred.std(ddof=1) / truth.std(ddof=1))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--local', required=True)
    a = ap.parse_args()
    M = json.load(open(a.models))['models']
    rng = np.random.default_rng(SEED)
    rows = {}
    for gender in ('male', 'female'):
        files = sorted(glob.glob(os.path.join(OFFICIAL, gender, '*', '*.gz')))
        body, hit = ht.Body(gender), ht.Hit(gender)
        rows[gender] = []
        t0 = time.time()
        for i, f in enumerate(files):
            with gzip.open(f, 'rb') as fh:
                d = pickle.load(fh)
            sd = d['smpl_dict']
            betas = np.asarray(sd['betas'], float)[:ht.NB]
            pose = np.asarray(sd['pose'], float)
            bp = pose[3:72].copy()
            bp[-6:] = 0
            joints = hit.smpl(betas, bp, pose[:3]).joints[0].cpu().numpy().astype(float)
            meas = cf.measure(body, betas)
            meas['hip_cm'] = hip_cm(body, betas)
            inputs = {'BMXHT': meas['height_cm'], 'BMXWT': meas['mass_kg'], 'BMXWAIST': meas['waist_cm'],
                      'BMXTHICR': meas['thigh_cm'], 'BMXCALF': meas['calf_cm'], 'BMXARMC': meas['arm_cm'],
                      'BMXHIP': meas['hip_cm']}
            rec = {'split': f.split(os.sep)[-2], 'measures': meas,
                   'pred_9906': predict(M['9906'][gender], inputs), 'pred_1718': predict(M['1718'][gender], inputs),
                   'mri': {str(s): mri_truth(d, joints, s / 100) for s in SHIFTS_CM}}
            rows[gender].append(rec)
            if (i + 1) % 50 == 0:
                print(f'{gender} {i + 1}/{len(files)} {time.time() - t0:.0f}s', flush=True)
        del hit
    json.dump(rows, open(a.local, 'w'))
    # aggregates
    out = {'test': 't-tissue-nhanes-regional', 'checks': '2-3 (+4 HIT part)', 'seed': SEED, 'per_sex': {}}
    for gender, R in rows.items():
        g = {'n': len(R), 'splits': {s: sum(r['split'] == s for r in R) for s in ('train', 'val', 'test')}}
        # check 2: avatar circumferences against NHANES's expectation for that sex, height and weight
        c2 = {}
        for c, key in (('BMXWAIST', 'waist_cm'), ('BMXTHICR', 'thigh_cm'), ('BMXCALF', 'calf_cm'), ('BMXARMC', 'arm_cm')):
            coef = np.array(M['9906'][gender]['circ_from_HW'][c])
            exp = np.array([coef @ [1, r['measures']['height_cm'], r['measures']['mass_kg']] for r in R])
            got = np.array([r['measures'][key] for r in R])
            c2[key] = {'mean_offset_cm': float((got - exp).mean()), 'sd_offset_cm': float((got - exp).std(ddof=1)),
                       'nhanes_resid_sd_cm': M['9906'][gender]['circ_resid_sd'][c], **pearson(got, exp)}
        g['check2'] = c2
        g['measures_mean'] = {k: float(np.mean([r['measures'][k] for r in R])) for k in R[0]['measures']}
        # check 3 at the planned boundary, and the sensitivity shifts
        for s in SHIFTS_CM:
            key = str(s)
            res = {}
            for t in TARGETS:
                y = [r['mri'][key][t] for r in R]
                e = {}
                for model in ('HW', 'CIRC'):
                    p = [r['pred_9906'][model][t] for r in R]
                    e[model] = {**pearson(p, y), **agreement(p, y)}
                for model in ('HW', 'WH'):
                    p = [r['pred_1718'][model][t] for r in R]
                    e[f'1718_{model}'] = pearson(p, y)
                if t == 'trunk_share':
                    e['gain_r_CIRC_vs_HW'] = boot_r_gain(y, [r['pred_9906']['CIRC'][t] for r in R],
                                                         [r['pred_9906']['HW'][t] for r in R], rng)
                res[t] = e
            res['mri_mean'] = {t: float(np.mean([r['mri'][key][t] for r in R])) for t in TARGETS}
            g[f'check3_shift_{s}cm'] = res
        out['per_sex'][gender] = g
    json.dump(out, open(a.out, 'w'), indent=1)
    for gender, g in out['per_sex'].items():
        c = g['check3_shift_0cm']
        print(gender, g['n'], {t: (round(c[t]['HW']['r'], 3), round(c[t]['CIRC']['r'], 3)) for t in TARGETS},
              'gain', c['trunk_share']['gain_r_CIRC_vs_HW'])


if __name__ == '__main__':
    main()
