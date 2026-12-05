"""t-tissue-nhanes-regional, NHANES part: fit HW, CIRC, Lee-replication and CIRC-WH models; score checks 1 and 4.

    python nhanes_regional.py --data ~/rehab-agent-data/datasets/nhanes --out models.json [--zenodo data_study.csv]

Data (CDC, public domain; sha256 in the data folder): DEMO, BMX, DXX for 1999-2000, 2001-2002 (_B), 2003-2004 (_C),
2005-2006 (_D); DEMO_J, BMX_J, DXX_J for 2017-2018. Plan: plan/nodes/t-tissue-nhanes-regional.md.

Imputation (CDC codebooks, read 2026-12-05). 1999-2004 flags: 0 not imputed, 1 imputed, 2 highly variable.
2005-2006: 0 not imputed, 1 soft tissue only, 2 bone only, 3 both, 4 highly variable. A participant is **observed**
when neither leg nor the trunk had soft tissue imputed (1999-2004: flag 0; 2005-2006: flag 0 or 2). Highly variable
imputations are left out entirely (CDC moves them to separate files). Training uses all five implicates; judging uses
observed participants only.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

CYCLES = {'1999-2000': '', '2001-2002': '_B', '2003-2004': '_C', '2005-2006': '_D'}
CIRC = ['BMXWAIST', 'BMXTHICR', 'BMXCALF', 'BMXARMC']
HW = ['BMXHT', 'BMXWT']
TARGETS = ['leg_fat', 'trunk_fat', 'leg_lean', 'trunk_lean', 'trunk_share']
SEED = 20261205
N_BOOT = 2000


def load_cycle(d, s):
    demo = pd.read_sas(os.path.join(d, f'DEMO{s}.xpt'))[['SEQN', 'RIAGENDR', 'RIDAGEYR', 'RIDRETH1', 'RIDEXPRG']]
    bmx = pd.read_sas(os.path.join(d, f'BMX{s}.xpt'))
    dxx = pd.read_sas(os.path.join(d, f'DXX{s}.xpt'))
    for c in ('DXIRL', 'DXILL', 'DXITR'):
        dxx[c] = dxx[c].round()        # SAS transport files store 0 as ~5e-79
    late = s == '_D'
    hv = (dxx[['DXIRL', 'DXILL', 'DXITR']] == (4 if late else 2)).any(axis=1)
    ok = [0, 2] if late else [0]
    observed = dxx.DXIRL.isin(ok) & dxx.DXILL.isin(ok) & dxx.DXITR.isin(ok)
    dxx = dxx.assign(observed=observed)[~hv]
    df = dxx.merge(demo, on='SEQN').merge(bmx[['SEQN'] + HW + CIRC], on='SEQN')
    return df


def targets(df):
    out = pd.DataFrame(index=df.index)
    out['leg_fat'] = (df.DXXLLFAT + df.DXXRLFAT) / 1000
    out['trunk_fat'] = df.DXXTRFAT / 1000
    out['leg_lean'] = (df.DXDLLLE + df.DXDRLLE) / 1000
    out['trunk_lean'] = df.DXDTRLE / 1000
    out['trunk_share'] = 100 * out.trunk_fat / (out.trunk_fat + out.leg_fat)
    out['total_fat'] = df.DXDTOFAT / 1000
    return out


def design(df, cols, lee=False):
    X = [np.ones(len(df))] + [df[c].to_numpy(float) for c in cols]
    if lee:
        X += [df.RIDAGEYR.to_numpy(float)] + [(df.RIDRETH1 == k).to_numpy(float) for k in (1, 2, 4, 5)]
    return np.column_stack(X)


def fit(X, y):
    return np.linalg.lstsq(X, y, rcond=None)[0]


def r2(y, p):
    return float(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def boot_gain(y, pa, pb, rng, metric=r2):
    """Paired bootstrap of metric(pa) - metric(pb): point estimate and 95 % percentile interval."""
    n = len(y)
    g = []
    for _ in range(N_BOOT):
        i = rng.integers(0, n, n)
        g.append(metric(y[i], pa[i]) - metric(y[i], pb[i]))
    return {'gain': float(metric(y, pa) - metric(y, pb)), 'ci95': [float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5))]}


def nhanes_9906(data):
    frames = []
    for cyc, s in CYCLES.items():
        df = load_cycle(data, s)
        df['cycle'] = cyc
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df = df[(df.RIDAGEYR >= 20) & (df.RIDAGEYR <= 69) & (df.RIDEXPRG != 1)]
    df = df.dropna(subset=HW + CIRC + ['DXXLLFAT', 'DXXRLFAT', 'DXXTRFAT', 'DXDLLLE', 'DXDRLLE', 'DXDTRLE', 'DXDTOFAT'])
    return pd.concat([df.reset_index(drop=True), targets(df.reset_index(drop=True))], axis=1)


def split(seqns, rng):
    u = np.array(sorted(set(seqns)))
    perm = rng.permutation(u)
    return set(perm[: len(u) // 2])


def run_9906(data, rng):
    df = nhanes_9906(data)
    train_ids = split(df.SEQN.unique(), rng)
    df['train'] = df.SEQN.isin(train_ids)
    models, res = {}, {'counts': {}, 'check1': {}, 'per_cycle': {}, 'all_participants': {}}
    for sex, code in (('male', 1), ('female', 2)):
        d = df[df.RIAGENDR == code]
        tr, te = d[d.train], d[~d.train]
        te_obs = te[te.observed & (te._MULT_ == 1)]          # observed values are identical in every implicate
        people = d[d._MULT_ == 1]
        res['counts'][sex] = {'participants': int(len(people)), 'train': int(people.train.sum()),
                              'heldout_observed': int(len(te_obs)),
                              'imputed_share': float(1 - people.observed.mean())}
        m = {}
        for name, cols, lee in (('HW', HW, False), ('CIRC', HW + CIRC, False)):
            m[name] = {t: np.mean([fit(design(tr[tr._MULT_ == k], cols), tr[tr._MULT_ == k][t].to_numpy())
                                   for k in range(1, 6)], axis=0).tolist() for t in TARGETS}
        lee_coef = np.mean([fit(design(tr[tr._MULT_ == k], HW + ['BMXWAIST'], lee=True), tr[tr._MULT_ == k].total_fat.to_numpy())
                            for k in range(1, 6)], axis=0)
        models[sex] = {'cols': {'HW': HW, 'CIRC': HW + CIRC}, **m}
        # check 1 on held-out observed participants
        c1 = {}
        for t in TARGETS:
            y = te_obs[t].to_numpy()
            p = {n: design(te_obs, models[sex]['cols'][n]) @ np.array(m[n][t]) for n in ('HW', 'CIRC')}
            c1[t] = {'r2_HW': r2(y, p['HW']), 'r2_CIRC': r2(y, p['CIRC'])}
            if t == 'trunk_share':
                c1[t]['gain_CIRC_vs_HW'] = boot_gain(y, p['CIRC'], p['HW'], rng)
        y = te_obs.total_fat.to_numpy()
        c1['lee_total_fat_r2'] = r2(y, design(te_obs, HW + ['BMXWAIST'], lee=True) @ lee_coef)
        res['check1'][sex] = c1
        # reported: per cycle (observed) and all participants averaged over implicates
        res['per_cycle'][sex] = {}
        for cyc in CYCLES:
            q = te_obs[te_obs.cycle == cyc]
            if len(q) > 30:
                res['per_cycle'][sex][cyc] = {t: {n: r2(q[t].to_numpy(), design(q, models[sex]['cols'][n]) @ np.array(m[n][t]))
                                                  for n in ('HW', 'CIRC')} | {'n': int(len(q))} for t in TARGETS}
        allp = {}
        for t in TARGETS:
            allp[t] = {n: float(np.mean([r2(te[te._MULT_ == k][t].to_numpy(),
                                            design(te[te._MULT_ == k], models[sex]['cols'][n]) @ np.array(m[n][t]))
                                         for k in range(1, 6)])) for n in ('HW', 'CIRC')}
        res['all_participants'][sex] = allp
        # circumference expected from height and weight (for check 2)
        models[sex]['circ_from_HW'] = {c: fit(design(tr[tr._MULT_ == 1], HW), tr[tr._MULT_ == 1][c].to_numpy()).tolist()
                                       for c in CIRC}
        models[sex]['circ_resid_sd'] = {c: float(np.std(tr[tr._MULT_ == 1][c] - design(tr[tr._MULT_ == 1], HW)
                                                        @ np.array(models[sex]['circ_from_HW'][c]))) for c in CIRC}
    return models, res


def run_1718(data, rng):
    demo = pd.read_sas(os.path.join(data, 'DEMO_J.xpt'))[['SEQN', 'RIAGENDR', 'RIDAGEYR', 'RIDEXPRG']]
    bmx = pd.read_sas(os.path.join(data, 'BMX_J.xpt'))[['SEQN', 'BMXHT', 'BMXWT', 'BMXWAIST', 'BMXHIP']]
    dxx = pd.read_sas(os.path.join(data, 'DXX_J.xpt'))
    dxx = dxx[dxx.DXAEXSTS == 1]
    df = dxx.merge(demo, on='SEQN').merge(bmx, on='SEQN')
    df = df[(df.RIDAGEYR >= 20) & (df.RIDAGEYR <= 69) & (df.RIDEXPRG != 1)]
    df = df.dropna(subset=['BMXHT', 'BMXWT', 'BMXWAIST', 'BMXHIP', 'DXXLLFAT', 'DXXRLFAT', 'DXXTRFAT', 'DXDLLLE', 'DXDRLLE', 'DXDTRLE', 'DXDTOFAT'])
    df = pd.concat([df.reset_index(drop=True), targets(df.reset_index(drop=True))], axis=1)
    tr_ids = split(df.SEQN, rng)
    models, res = {}, {}
    for sex, code in (('male', 1), ('female', 2)):
        d = df[df.RIAGENDR == code]
        tr, te = d[d.SEQN.isin(tr_ids)], d[~d.SEQN.isin(tr_ids)]
        cols = {'HW': HW, 'WH': HW + ['BMXWAIST', 'BMXHIP']}
        m = {n: {t: fit(design(tr, c), tr[t].to_numpy()).tolist() for t in TARGETS} for n, c in cols.items()}
        models[sex] = {'cols': cols, **m}
        res[sex] = {'n_train': int(len(tr)), 'n_heldout': int(len(te))}
        for t in TARGETS:
            y = te[t].to_numpy()
            p = {n: design(te, cols[n]) @ np.array(m[n][t]) for n in cols}
            res[sex][t] = {'r2_HW': r2(y, p['HW']), 'r2_WH': r2(y, p['WH'])}
    return models, res


def zenodo_check(path, models):
    z = pd.read_csv(path, sep=';', encoding='utf-8-sig')
    out = {}
    for sex in ('male', 'female'):
        sel = z.Sex.astype(str).str.lower().str[0].isin(['m'] if sex == 'male' else ['f', 'w'])
        if not sel.any():
            sel = z.Sex.astype(str).isin(['1'] if sex == 'male' else ['2'])
        q = z[sel].rename(columns={'Body.height..cm.': 'BMXHT', 'Weight..kg.': 'BMXWT', 'Waist.girth..cm.': 'BMXWAIST',
                                   'Thigh.girth.left..horizontal...cm.': 'BMXTHICR', 'calf.girth.left..cm.': 'BMXCALF',
                                   'Upper.arm.girth.left..cm.': 'BMXARMC', 'Hip.girth..cm.': 'BMXHIP'})
        q = q.dropna(subset=HW + CIRC + ['Relative.fat.mass.value'])
        y = q['Relative.fat.mass.value'].to_numpy(float)
        res = {'n': int(len(q))}
        for n in ('HW', 'CIRC'):
            mm = models['9906'][sex]
            fat = sum(design(q, mm['cols'][n]) @ np.array(mm[n][t]) for t in ('leg_fat', 'trunk_fat'))
            res[f'r_{n}'] = float(np.corrcoef(100 * fat / q.BMXWT, y)[0, 1])
        out[sex] = res
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--zenodo')
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)
    m9906, r9906 = run_9906(os.path.expanduser(a.data), rng)
    m1718, r1718 = run_1718(os.path.expanduser(a.data), rng)
    models = {'9906': m9906, '1718': m1718}
    out = {'test': 't-tissue-nhanes-regional', 'seed': SEED, 'nhanes_1999_2006': r9906, 'nhanes_2017_2018_WH': r1718,
           'models': models}
    if a.zenodo:
        out['zenodo_check4'] = zenodo_check(os.path.expanduser(a.zenodo), models)
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != 'models'}, indent=1))


if __name__ == '__main__':
    main()
