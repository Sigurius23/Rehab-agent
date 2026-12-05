"""t-tissue-hit-mri, checks 1-3: HIT's subcutaneous-fat fractions against MRI on the HIT test split.

    python score_mri.py --dry-run          # one subject, predictions only, no MRI numbers (allowed before approval)
    python score_mri.py --out <json>       # the run (only after the owner approves the expected result)

Data: ~/rehab-agent-data/kinematics/hit/dataset/hf_test/{male,female}/test/*.gz (Hugging Face varora/HIT,
Max Planck licence). Files are gzipped pickles holding numpy arrays only (scanned on download, 2026-12-05).
The output holds aggregates and per-subject numbers under anonymous indices, no subject ids.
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
import hit_tools as ht  # noqa: E402

TEST = os.path.join(ht.DATA, 'dataset', 'hf_test')
MRI = {1: 'lean', 2: 'fat', 3: 'lean', 4: 'bone'}   # LT, AT, VAT (counted as lean, as HIT does), BONE


def load(path):
    with gzip.open(path, 'rb') as f:
        return pickle.load(f)


def subject_params(d):
    s = d['smpl_dict']
    pose = np.asarray(s['pose'], dtype=np.float64)
    body_pose = pose[3:72].copy()
    body_pose[-6:] = 0                       # hands unposed, as HIT's loader does
    return {'betas': np.asarray(s['betas'], dtype=np.float64)[:ht.NB], 'global_orient': pose[:3],
            'body_pose': body_pose, 'trans': np.asarray(s['trans'], dtype=np.float64)}


def mri_volumes(d, joints):
    """MRI truth: tissue volume per region (m^3). Voxels -> metres as HIT's loader; minus the fit's translation."""
    seg = np.asarray(d['mri_seg']).transpose(1, 2, 0)       # (rows, cols, slices), as hf_to_hit
    res, cen = np.asarray(d['resolution']), np.asarray(d['center'])
    idx = np.argwhere(seg > 0)
    s = idx[:, 2].clip(0, len(res) - 1)
    pts = (idx - cen[s]) * res[s] - np.asarray(d['smpl_dict']['trans'])
    cell = np.prod(res[s], axis=1)
    reg = ht.region_of(pts, joints)
    lab = seg[idx[:, 0], idx[:, 1], idx[:, 2]]
    vol = {name: {t: 0.0 for t in ('lean', 'fat', 'bone')} for name in ('legs', 'trunk')}
    for r, name in ((0, 'legs'), (1, 'trunk')):
        m = reg == r
        for code, t in MRI.items():
            vol[name][t] += float(cell[m & (lab == code)].sum())
    return vol


def pearson_ci(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    r = float(np.corrcoef(x, y)[0, 1])
    n = len(x)
    z, se = np.arctanh(r), 1 / np.sqrt(n - 3)
    return {'r': r, 'ci95': [float(np.tanh(z - 1.96 * se)), float(np.tanh(z + 1.96 * se))], 'n': n}


def run_subject(hit, body, d, with_mri):
    p = subject_params(d)
    so = hit.smpl(p['betas'], p['body_pose'], p['global_orient'])
    joints = so.joints[0].cpu().numpy().astype(np.float64)
    h, vol = ht.standing_height_volume(body, p['betas'])
    b2, fit = ht.fit_height_volume(body, h, vol)
    out = {'height_m': h, 'standing_volume_l': 1000 * vol, 'p2_fit': fit, 'p2_betas': b2.tolist()}
    for name, b in (('p1', p['betas']), ('p2', b2), ('p0', np.zeros(ht.NB))):
        out[name] = hit.fractions(b, p['body_pose'], p['global_orient'])
    if with_mri:
        out['mri'] = ht.summarise(mri_volumes(d, joints))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    results = {}
    for gender in ('male', 'female'):
        files = sorted(glob.glob(os.path.join(TEST, gender, 'test', '*.gz')))
        if a.dry_run:
            files = files[:1] if gender == 'male' else []
        if not files:
            continue
        hit, body = ht.Hit(gender), ht.Body(gender)
        rows = []
        for i, f in enumerate(files):
            t0 = time.time()
            r = run_subject(hit, body, load(f), with_mri=not a.dry_run)
            r['index'] = i
            rows.append(r)
            print(f'{gender} {i + 1}/{len(files)} {time.time() - t0:.0f}s', flush=True)
        results[gender] = {'subjects': rows}
        del hit
    if a.dry_run:
        r = results['male']['subjects'][0]
        print(json.dumps({k: r[k] for k in ('height_m', 'standing_volume_l', 'p2_fit')}, indent=1))
        for k in ('p1', 'p2', 'p0'):
            print(k, {m: round(r[k][m], 1) for m in ('sat_whole', 'sat_legs', 'sat_trunk', 'trunk_share')},
                  'points', r[k]['n_points'], 'empty inside (L)', round(r[k]['empty_inside_l'], 2))
        return
    summary = {}
    for gender, g in results.items():
        rows = g['subjects']
        s = {}
        for m in ('sat_whole', 'trunk_share', 'sat_legs', 'sat_trunk'):
            truth = [r['mri'][m] for r in rows]
            s[m] = {'mri_mean': float(np.mean(truth)), 'mri_sd': float(np.std(truth, ddof=1))}
            for k in ('p1', 'p2', 'p0'):
                pred = [r[k][m] for r in rows]
                err = np.asarray(pred) - np.asarray(truth)
                e = {'mae': float(np.abs(err).mean()), 'bias': float(err.mean())}
                if k != 'p0':
                    e.update(pearson_ci(pred, truth))
                s[m][k] = e
        summary[gender] = s
    out = {'test': 't-tissue-hit-mri', 'checks': '1-3', 'summary': summary, 'per_subject': results}
    with open(a.out, 'w') as f:
        json.dump(out, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
