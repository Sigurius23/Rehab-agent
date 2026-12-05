"""Tissue fractions from a body shape with HIT, and the shape helpers the test and the animation share.

Runs in the HIT environment (`~/rehab-agent-data/kinematics/envs/hit`, HIT pinned at 43e20b2 in `upstream/`).
Test: plan/nodes/t-tissue-hit-mri.md. Nothing here reads MRI; `score_mri.py` does that.

- `Body`: an SMPL body of one sex as plain numpy (template, 10 shape directions, joint regressor), for shape work.
- `standing_height_volume`: height and volume of the standing (zero-pose) body for given shape parameters.
- `fit_height_volume`: shape parameters closest to a starting point (zero by default) whose standing body has a
  given height and volume.
- `male_to_female`: female shape parameters whose standing body best matches a male-space body (least squares on
  the vertices; SKEL's male skin, which HSMR uses, is SMPL male).
- `Hit`: HIT for one sex; `fractions` samples a 5 mm grid inside the posed body, labels each point and returns
  volumes per tissue and region.

Regions are measured along the body's long axis: from the mean hip joint towards the mean shoulder joint.
legs = below the hip level, trunk = hip level to shoulder level. Head and arms are not counted.
"""
from __future__ import annotations

import os
import pickle

import numpy as np
from scipy.optimize import least_squares

os.environ['WANDB_MODE'] = 'disabled'    # HIT's training logs to wandb; inference never should

HIT_ROOT = os.path.expanduser('~/rehab-agent/upstream/MarilynKeller/HIT')
DATA = os.path.expanduser('~/rehab-agent-data/kinematics/hit')
SMPL_DIR = os.path.join(DATA, 'body_models', 'smpl')
LABELS = {0: 'empty', 1: 'lean', 2: 'fat', 3: 'bone'}   # HIT's order (config mri_labels: NO, LT, AT, BONE)
HIPS, SHOULDERS = (1, 2), (16, 17)                       # SMPL joint indices
NB = 10                                                  # shape parameters HIT takes


class Body:
    """SMPL of one sex, standing (zero pose), as numpy."""

    def __init__(self, gender: str):
        with open(os.path.join(SMPL_DIR, f'SMPL_{gender.upper()}.pkl'), 'rb') as f:
            d = pickle.load(f, encoding='latin1')
        self.gender = gender
        self.v_template = np.asarray(d['v_template'], dtype=np.float64)
        self.shapedirs = np.asarray(d['shapedirs'], dtype=np.float64)[:, :, :NB]
        self.faces = np.asarray(d['f'], dtype=np.int64)
        jr = d['J_regressor']
        self.J_regressor = np.asarray(jr.todense() if hasattr(jr, 'todense') else jr, dtype=np.float64)

    def verts(self, betas) -> np.ndarray:
        return self.v_template + self.shapedirs @ np.asarray(betas, dtype=np.float64)[:NB]


def mesh_volume(v: np.ndarray, f: np.ndarray) -> float:
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    return float(abs(np.einsum('ij,ij->i', a, np.cross(b, c)).sum()) / 6.0)


def standing_height_volume(body: Body, betas) -> tuple[float, float]:
    v = body.verts(betas)
    return float(v[:, 1].max() - v[:, 1].min()), mesh_volume(v, body.faces)


def fit_height_volume(body: Body, height: float, volume: float, start=None) -> tuple[np.ndarray, dict]:
    """Shape parameters nearest `start` (zero by default) whose standing body has this height (m) and volume (m^3).

    Height is held to 1 mm and volume to 0.1 %; the pull towards `start` has unit weight per parameter.
    """
    b0 = np.zeros(NB) if start is None else np.asarray(start, dtype=np.float64)[:NB]

    def res(b):
        h, vol = standing_height_volume(body, b)
        return np.concatenate([[(h - height) / 0.001, (vol - volume) / (0.001 * volume)], b - b0])

    sol = least_squares(res, b0.copy(), method='lm', x_scale=1.0)
    h, vol = standing_height_volume(body, sol.x)
    return sol.x, {'height_err_mm': 1000 * (h - height), 'volume_err_pct': 100 * (vol - volume) / volume,
                   'shift_from_start': float(np.linalg.norm(sol.x - b0))}


def male_to_female(betas_male, male: Body, female: Body) -> tuple[np.ndarray, float]:
    """Female shape parameters best matching the male-space standing body; returns them and the vertex RMS (m)."""
    target = male.verts(betas_male)
    # both standing bodies share topology; compare after removing the mean (feet-to-floor offsets differ slightly)
    A = female.shapedirs.reshape(-1, NB)
    t = (target - target.mean(0)) - (female.v_template - female.v_template.mean(0))
    A0 = (female.shapedirs - female.shapedirs.mean(0, keepdims=True)).reshape(-1, NB)
    b, *_ = np.linalg.lstsq(A0, t.reshape(-1), rcond=None)
    fit = female.verts(b)
    rms = float(np.sqrt((((fit - fit.mean(0)) - (target - target.mean(0))) ** 2).sum(1).mean()))
    return b, rms


def region_axis(joints: np.ndarray):
    """Origin at the mean hip joint, unit axis towards the mean shoulder joint, and the shoulder level on it."""
    hip = joints[list(HIPS)].mean(0)
    sho = joints[list(SHOULDERS)].mean(0)
    axis = (sho - hip) / np.linalg.norm(sho - hip)
    return hip, axis, float(np.dot(sho - hip, axis))


def region_of(points: np.ndarray, joints: np.ndarray) -> np.ndarray:
    """0 = legs (below the hips), 1 = trunk (hips to shoulders), -1 = not counted (above the shoulders)."""
    hip, axis, top = region_axis(joints)
    s = (points - hip) @ axis
    r = np.full(len(points), -1, dtype=np.int8)
    r[s < 0] = 0
    r[(s >= 0) & (s < top)] = 1
    return r


def summarise(volumes: dict) -> dict:
    """volumes[region][tissue] in m^3 -> SAT fractions (points) per region and the trunk share."""
    out = {}
    for reg in ('legs', 'trunk'):
        v = volumes[reg]
        body = v['lean'] + v['fat'] + v['bone']
        out[f'sat_{reg}'] = 100 * v['fat'] / body if body > 0 else float('nan')
    fat = volumes['legs']['fat'] + volumes['trunk']['fat']
    body = sum(volumes[r][t] for r in ('legs', 'trunk') for t in ('lean', 'fat', 'bone'))
    out['sat_whole'] = 100 * fat / body
    out['trunk_share'] = 100 * volumes['trunk']['fat'] / fat if fat > 0 else float('nan')
    out['volume_l'] = {r: {t: 1000 * volumes[r][t] for t in ('lean', 'fat', 'bone')} for r in ('legs', 'trunk')}
    return out


class Hit:
    """HIT for one sex on the GPU."""

    def __init__(self, gender: str, device: str = 'cuda:0', compression: bool = True):
        import torch
        from hit.utils.model import HitLoader
        self.torch = torch
        self.device = torch.device(device)
        cwd = os.getcwd()
        os.chdir(HIT_ROOT)              # HIT resolves some paths relative to its repository
        try:
            self.hl = HitLoader.from_expname(f'hit_{gender}', ckpt_choice='best')
            self.hl.load()
        finally:
            os.chdir(cwd)
        self.hl.hit_model.apply_compression = compression
        self.hl.hit_model.eval()
        self.gender = gender

    def smpl(self, betas, body_pose=None, global_orient=None):
        t = self.torch
        b = t.tensor(np.asarray(betas, dtype=np.float32)[None, :NB], device=self.device)
        bp = t.zeros(1, 69, device=self.device) if body_pose is None else \
            t.tensor(np.asarray(body_pose, dtype=np.float32)[None], device=self.device)
        go = t.zeros(1, 3, device=self.device) if global_orient is None else \
            t.tensor(np.asarray(global_orient, dtype=np.float32)[None], device=self.device)
        with t.no_grad():
            return self.hl.smpl(betas=b, body_pose=bp, global_orient=go, transl=t.zeros(1, 3, device=self.device))

    def labels(self, points: np.ndarray, smpl_output, chunk: int = 200_000) -> np.ndarray:
        """HIT's tissue label per posed point. Skinning weights and part ids come from the nearest body surface,
        as in HIT's own evaluation (`get_skinning_weights`)."""
        from hit.utils.smpl_utils import get_skinning_weights
        t = self.torch
        verts = smpl_output.vertices[0].cpu().numpy()
        out = np.empty(len(points), dtype=np.int8)
        with t.no_grad():
            for i in range(0, len(points), chunk):
                pc = points[i:i + chunk].astype(np.float32)
                sw, part = get_skinning_weights(pc, verts, self.hl.smpl)
                p = t.tensor(pc, device=self.device)[None]
                occ = self.hl.hit_model.query(p, smpl_output, eval_mode=True,
                                              part_id=t.as_tensor(part)[None].to(self.device),
                                              skinning_weights=t.as_tensor(sw)[None].float().to(self.device))['pred_occ']
                out[i:i + chunk] = occ[0].argmax(-1).cpu().numpy().astype(np.int8)
        return out

    def fractions(self, betas, body_pose=None, global_orient=None, spacing: float = 0.005) -> dict:
        """Label a grid inside the posed body; volumes per region and tissue (m^3) plus the summary."""
        from pysdf import SDF
        so = self.smpl(betas, body_pose, global_orient)
        v = so.vertices[0].cpu().numpy().astype(np.float64)
        j = so.joints[0].cpu().numpy().astype(np.float64)
        lo, hi = v.min(0) - spacing, v.max(0) + spacing
        axes = [np.arange(lo[k], hi[k], spacing) + spacing / 2 for k in range(3)]
        g = np.stack(np.meshgrid(*axes, indexing='ij'), -1).reshape(-1, 3)
        g = g[SDF(v, np.asarray(self.hl.smpl.faces, dtype=np.uint32)).contains(g)]
        reg = region_of(g, j)
        keep = reg >= 0
        g, reg = g[keep], reg[keep]
        lab = self.labels(g, so)
        cell = spacing ** 3
        vol = {name: {LABELS[k]: float(((reg == r) & (lab == k)).sum() * cell) for k in (1, 2, 3)}
               for r, name in ((0, 'legs'), (1, 'trunk'))}
        res = summarise(vol)
        res['n_points'] = int(len(g))
        res['empty_inside_l'] = float((lab == 0).sum() * cell * 1000)
        return res
