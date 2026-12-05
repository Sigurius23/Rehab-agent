"""t-tissue-hit-mri, checks 4-5: the same person's videos give the same fat fractions (LabValidation, HSMR).

    python score_labval.py --dry-run       # one trial, no consistency numbers (allowed before approval)
    python score_labval.py --out <json>    # the run (only after the owner approves the expected result)

Per trial: HSMR's shape (the median over the trial's valid frames, `betas_median` in the sequence's metadata;
SMPL-male space, since HSMR uses SKEL male), converted to the female space for women, then held to the subject's
recorded height and mass (volume = mass / 1000 kg/m^3), then HIT standing (zero pose, no lying compression).
Sequences: ~/rehab-agent-data/kinematics/bench/runs_round2/<subject>/<trial>/hsmr_route/skel_seq.npz (round 2,
stored frames, one camera). Subject data: sessionMetadata.yaml of each subject.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hit_tools as ht  # noqa: E402

BENCH = os.path.expanduser('~/rehab-agent-data/kinematics/bench/runs_round2')
META = os.path.expanduser('~/rehab-agent-data/datasets/opencap-labvalidation/videos-synced/LabValidation_withVideos')
DENSITY = 1000.0


def subject_meta(subject):
    out = {}
    with open(os.path.join(META, subject, 'sessionMetadata.yaml')) as f:
        for line in f:
            k, _, v = line.partition(':')
            if k in ('height_m', 'mass_kg'):
                out[k] = float(v)
            elif k == 'sex':
                out['sex'] = v.strip()
    return out


def trials():
    rows = []
    for f in sorted(glob.glob(os.path.join(BENCH, 'subject*', '*', 'hsmr_route', 'skel_seq.npz'))):
        parts = f.split(os.sep)
        rows.append((parts[-4], parts[-3], f))
    return rows


def icc_1_1(groups):
    """One-way random ICC(1,1) for unequal group sizes (k0 from the group sizes)."""
    groups = [np.asarray(g, float) for g in groups]
    n, N = len(groups), sum(len(g) for g in groups)
    grand = np.concatenate(groups).mean()
    msb = sum(len(g) * (g.mean() - grand) ** 2 for g in groups) / (n - 1)
    msw = sum(((g - g.mean()) ** 2).sum() for g in groups) / (N - n)
    k0 = (N - sum(len(g) ** 2 for g in groups) / N) / (n - 1)
    return float((msb - msw) / (msb + (k0 - 1) * msw))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    rows = trials()
    if a.dry_run:
        rows = [r for r in rows if r[0] == 'subject10'][:1]       # a woman, to exercise the conversion
    male, female = ht.Body('male'), ht.Body('female')
    hits = {}
    out = []
    for subject, trial, f in rows:
        t0 = time.time()
        meta = subject_meta(subject)
        gender = {'m': 'male', 'f': 'female'}[meta['sex']]
        d = np.load(f)
        b_male = np.asarray(json.loads(str(d['meta_json']))['betas_median'], dtype=np.float64)
        rec = {'subject': subject, 'trial': trial, 'gender': gender, 'betas_hsmr_male': b_male.tolist()}
        if gender == 'female':
            b, rms = ht.male_to_female(b_male, male, female)
            rec['conversion_rms_mm'] = 1000 * rms
        else:
            b = b_male
        body = female if gender == 'female' else male
        bh, fit = ht.fit_height_volume(body, meta['height_m'], meta['mass_kg'] / DENSITY, start=b)
        rec['fit'] = fit
        if gender not in hits:
            hits[gender] = ht.Hit(gender, compression=False)
        rec['tissue'] = hits[gender].fractions(bh)
        out.append(rec)
        print(f'{subject} {trial} {time.time() - t0:.0f}s', flush=True)
    if a.dry_run:
        r = out[0]
        print({k: r[k] for k in ('subject', 'trial', 'gender', 'fit')}, 'conversion rms mm', r.get('conversion_rms_mm'))
        print('tissue', {m: round(r['tissue'][m], 1) for m in ('sat_whole', 'sat_legs', 'sat_trunk', 'trunk_share')},
              'points', r['tissue']['n_points'])
        return
    by = {}
    for r in out:
        by.setdefault(r['subject'], []).append(r)
    summary = {}
    for m in ('sat_whole', 'trunk_share'):
        groups = [[r['tissue'][m] for r in rs] for rs in by.values()]
        summary[m] = {'within_subject_sd_mean': float(np.mean([np.std(g, ddof=1) for g in groups])),
                      'within_subject_sd_max': float(np.max([np.std(g, ddof=1) for g in groups])),
                      'between_subject_sd_of_means': float(np.std([np.mean(g) for g in groups], ddof=1)),
                      'icc_1_1': icc_1_1(groups), 'subjects': len(groups), 'trials': sum(map(len, groups))}
    conv = [r['conversion_rms_mm'] for r in out if 'conversion_rms_mm' in r]
    summary['female_conversion_rms_mm'] = {'median': float(np.median(conv)), 'max': float(np.max(conv)),
                                           'trials': len(conv)}
    summary['per_subject'] = {s: {'gender': rs[0]['gender'], 'sat_whole_mean': float(np.mean([r['tissue']['sat_whole'] for r in rs])),
                                  'sat_whole_sd': float(np.std([r['tissue']['sat_whole'] for r in rs], ddof=1)),
                                  'trunk_share_mean': float(np.mean([r['tissue']['trunk_share'] for r in rs]))}
                              for s, rs in by.items()}
    with open(a.out, 'w') as f:
        json.dump({'test': 't-tissue-hit-mri', 'checks': '4-5', 'summary': summary, 'trials': out}, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
