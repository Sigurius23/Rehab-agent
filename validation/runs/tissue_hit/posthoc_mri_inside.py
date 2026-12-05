"""POST HOC (written after seeing t-tissue-hit-mri's result): is the -4 to -5 point bias the measurement's edge?

The judged MRI truth counts every labelled voxel; HIT's predictions only fill the fitted SMPL surface. About a sixth
of the body voxels lie outside that surface (one subject checked before the run: 17 %), and the outermost layer is
subcutaneous fat. This recomputes the MRI truth from voxels inside the subject's own fitted surface only and
compares P1 (own shape) with it. Output: aggregates only.

    python posthoc_mri_inside.py --pred ~/rehab-agent-data/kinematics/hit/results/mri.json --out <json>
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

import numpy as np
from pysdf import SDF

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hit_tools as ht  # noqa: E402
import score_mri as sm  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pred', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    pred = json.load(open(a.pred))['per_subject']
    out = {}
    for gender in ('male', 'female'):
        files = sorted(glob.glob(os.path.join(sm.TEST, gender, 'test', '*.gz')))
        hit = ht.Hit(gender)
        rows = []
        for i, f in enumerate(files):
            d = sm.load(f)
            p = sm.subject_params(d)
            so = hit.smpl(p['betas'], p['body_pose'], p['global_orient'])
            joints = so.joints[0].cpu().numpy().astype(np.float64)
            seg = np.asarray(d['mri_seg']).transpose(1, 2, 0)
            res, cen = np.asarray(d['resolution']), np.asarray(d['center'])
            idx = np.argwhere(seg > 0)
            s = idx[:, 2].clip(0, len(res) - 1)
            pts = (idx - cen[s]) * res[s] - np.asarray(d['smpl_dict']['trans'])
            verts = np.asarray(d['smpl_dict']['verts']) - np.asarray(d['smpl_dict']['trans'])
            inside = SDF(verts, np.asarray(d['smpl_dict']['faces'], dtype=np.uint32)).contains(pts)
            cell = np.prod(res[s], axis=1)
            reg = ht.region_of(pts, joints)
            lab = seg[idx[:, 0], idx[:, 1], idx[:, 2]]
            vol = {n: {t: 0.0 for t in ('lean', 'fat', 'bone')} for n in ('legs', 'trunk')}
            fat_out = fat_all = 0.0
            for r, n in ((0, 'legs'), (1, 'trunk')):
                m = (reg == r) & inside
                for code, t in sm.MRI.items():
                    vol[n][t] += float(cell[m & (lab == code)].sum())
                mr = reg == r
                fat_all += float(cell[mr & (lab == 2)].sum())
                fat_out += float(cell[mr & (lab == 2) & ~inside].sum())
            truth = ht.summarise(vol)
            pr = pred[gender]['subjects'][i]
            rows.append({'mri_all': pr['mri']['sat_whole'], 'mri_inside': truth['sat_whole'],
                         'mri_inside_trunk_share': truth['trunk_share'], 'p1': pr['p1']['sat_whole'],
                         'p1_trunk_share': pr['p1']['trunk_share'],
                         'share_of_fat_outside_surface': fat_out / fat_all,
                         'share_of_body_outside_surface': float(cell[(reg >= 0) & ~inside].sum() / cell[reg >= 0].sum())})
        p1 = np.array([r['p1'] for r in rows])
        res_ = {}
        for key in ('mri_all', 'mri_inside'):
            t = np.array([r[key] for r in rows])
            res_[key] = {'mri_mean': float(t.mean()), 'mri_sd': float(t.std(ddof=1)),
                         'p1_bias': float((p1 - t).mean()), 'p1_mae': float(np.abs(p1 - t).mean()),
                         'p1_r': float(np.corrcoef(p1, t)[0, 1])}
        ts = np.array([r['mri_inside_trunk_share'] for r in rows])
        ps = np.array([r['p1_trunk_share'] for r in rows])
        res_['trunk_share_inside'] = {'p1_r': float(np.corrcoef(ps, ts)[0, 1]), 'p1_bias': float((ps - ts).mean())}
        res_['share_of_fat_outside_surface_mean'] = float(np.mean([r['share_of_fat_outside_surface'] for r in rows]))
        res_['share_of_body_outside_surface_mean'] = float(np.mean([r['share_of_body_outside_surface'] for r in rows]))
        res_['p1_sd'] = float(p1.std(ddof=1))
        res_['n'] = len(rows)
        out[gender] = res_
        del hit
    json.dump({'analysis': 'post hoc, t-tissue-hit-mri', **out}, open(a.out, 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
