"""Step 2 of the tissue animation (HIT environment): fat and lean tissue on the skeleton, beside the video.

    PYOPENGL_PLATFORM=egl python render.py --person person.json --frames frames.npz --video in.avi --out clip.mp4

1. HIT (no lying compression) makes the person's fat, lean and bone surfaces in its canonical pose. The fat map is
   drawn on the person's own skin (SMPL): at each skin vertex, the distance to the nearer of HIT's lean tissue and
   bone (2026-12-06; drawing HIT's fat surface itself left holes where it dips under the skin, and fragments on the
   face). Head, hands and feet are plain skin.
2. Per frame, an SMPL pose of the person's own body is fitted to SKEL's skin (same sex, same shape, same topology);
   the skin follows it, and HIT's own skinning poses the lean surface.
3. SKEL's bones are drawn from their per-frame rigid transforms. Vertical position: each frame's lowest skin point
   sits on the floor, unless --seq is given and the video puts it clearly higher (a box, a jump's flight):
   then it sits at the height the camera track gives (see `heights_from_track`), drawn over a floor plane.
   Everything is first rotated so the heels' up axis is vertical (`gravity_rotation`; tilted cameras). --prop draws
   the trial's box or seat, placed from the motion (`props_from_motion`). Heights are labelled approximate (box
   within 0.03 m of mocap in two of three drop jumps, 0.10 m high in the third).

Writes the MP4 (H.264 through imageio-ffmpeg), a PNG of the middle frame, a GLB of that frame for a 3D viewer, and
a JSON with the fit residuals. With --tape (tape_tissue.py), the fat thickness in the legs and the trunk is
multiplied by the tape model's factor for that region (TAPE / size-only prediction, smoothed across the boundaries;
head and arms unchanged); the colours change, the body outline does not. Tier C: an estimate from body shape; "lean" includes muscle, organs and visceral fat.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import hit_tools as ht  # noqa: E402

COLOURS = {'bone': (0.93, 0.90, 0.82, 1.0), 'lean': (0.72, 0.20, 0.20, 1.0), 'fat': (0.98, 0.78, 0.25, 1.0)}
FAT_MAX_MM = 40.0
FAT_GATE_M = 0.025
SKIN_RGBA = (0.82, 0.82, 0.82, 1.0)


def linear(rgba):
    """pyrender gamma-corrects colours on output, so sRGB colours go in as linear values."""
    c = np.array(rgba, dtype=np.float32)
    c[..., :3] = c[..., :3] ** 2.2
    return c                           # colour scale of the fat map: 0 .. 40 mm and above
TO_GL = np.diag([1.0, -1.0, -1.0])          # camera frame (y down, z forward) -> OpenGL (y up, z to viewer)


def axis_angle(R):
    from scipy.spatial.transform import Rotation
    return Rotation.from_matrix(R).as_rotvec()


def fit_smpl_poses(hit, betas, skin, iters=1000, chunk=128):
    """Global orientation, body pose and translation per frame so SMPL's vertices match SKEL's skin."""
    import torch
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from skel_frames import kabsch          # numpy only at import time
    smpl = hit.hl.smpl.smpl
    dev = hit.device
    b = torch.tensor(np.asarray(betas, np.float32)[None], device=dev)
    with torch.no_grad():
        rest = smpl(betas=b, body_pose=torch.zeros(1, 69, device=dev),
                    global_orient=torch.zeros(1, 3, device=dev)).vertices[0].cpu().numpy()
    out = {'global_orient': [], 'body_pose': [], 'transl': [], 'rms_mm': []}
    torso = np.arange(len(rest))                  # whole body for the initial rigid alignment
    for i in range(0, len(skin), chunk):
        tgt = torch.tensor(skin[i:i + chunk], device=dev)
        n = len(tgt)
        go0, tr0 = [], []
        for f in range(n):
            R, t = kabsch(rest[torso], skin[i + f][torso])
            go0.append(axis_angle(R))
            tr0.append(t)
        go = torch.tensor(np.array(go0, np.float32), device=dev, requires_grad=True)
        tr = torch.tensor(np.array(tr0, np.float32), device=dev, requires_grad=True)
        bp = torch.zeros(n, 69, device=dev, requires_grad=True)
        opt = torch.optim.Adam([go, tr, bp], lr=0.02)
        for it in range(iters):
            v = smpl(betas=b.expand(n, -1), body_pose=bp, global_orient=go, transl=tr).vertices
            loss = ((v - tgt) ** 2).sum(-1).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            v = smpl(betas=b.expand(n, -1), body_pose=bp, global_orient=go, transl=tr).vertices
            rms = ((v - tgt) ** 2).sum(-1).mean(-1).sqrt() * 1000
        out['global_orient'].append(go.detach().cpu().numpy())
        out['body_pose'].append(bp.detach().cpu().numpy())
        out['transl'].append(tr.detach().cpu().numpy())
        out['rms_mm'].append(rms.cpu().numpy())
    return {k: np.concatenate(v) for k, v in out.items()}


def tissue_meshes(hit, betas):
    """HIT's fat and lean surfaces in its canonical pose for this body (as HIT's forward_rigged).

    Detached pieces whose vertices lie mostly away from the body (median > 25 mm outside the skin) are dropped;
    they are marching-cube fragments, not tissue."""
    import trimesh
    from pysdf import SDF
    import torch
    smpl = hit.hl.smpl
    b = torch.tensor(np.asarray(betas, np.float32)[None], device=hit.device)
    with torch.no_grad():
        xpose = smpl.forward(betas=b, body_pose=smpl.x_cano().to(hit.device), global_orient=None, transl=None)
    meshes = {}
    for name, ci in (('lean', 1), ('fat', 2), ('bone', 3)):
        with torch.no_grad():
            meshes[name] = hit.hl.hit_model.extract_mesh(xpose, channel=ci, grid_res=64, use_mise=True,
                                                         mise_resolution0=32, mise_depth=3, batch=None,
                                                         template=False, unposed=True,
                                                         color_mode='compression')[0]
    sdf = SDF(xpose.vertices[0].cpu().numpy(), np.asarray(hit.hl.smpl.faces, dtype=np.uint32))
    for k, m in meshes.items():
        parts = m.split(only_watertight=False)
        keep = [p for p in parts if np.median(-sdf(np.asarray(p.vertices))) < 0.025]   # pysdf: positive inside
        meshes[k] = trimesh.util.concatenate(keep) if keep else m
    cano = {'verts': xpose.vertices[0].cpu().numpy().astype(float), 'joints': xpose.joints[0].cpu().numpy().astype(float),
            'lbs_weights': hit.hl.smpl.smpl.lbs_weights.cpu().numpy()}
    return meshes, cano


def skin_fat_thickness(hit, betas):
    """Fat thickness (mm) per SMPL skin vertex in the canonical pose: the distance to HIT's lean tissue or bone,
    whichever is nearer, where HIT has a fat layer near that point (a fat-surface vertex within 25 mm; its vertices
    are ~1 cm apart, so a tighter gate zeroed half the pelvis), else 0; smoothed. Returns (thick_mm, meshes without
    bone, cano, canonical skin mesh)."""
    import trimesh
    from scipy.spatial import cKDTree
    meshes, cano = tissue_meshes(hit, betas)
    faces = np.asarray(hit.hl.smpl.faces, dtype=np.int64)
    cano_skin = trimesh.Trimesh(cano['verts'], faces, process=False)
    d_lean = cKDTree(np.asarray(meshes['lean'].vertices)).query(cano['verts'])[0]
    # over bone without muscle (shin, knee, ankle, iliac crest) the fat lies on the bone
    d_lean = np.minimum(d_lean, cKDTree(np.asarray(meshes.pop('bone').vertices)).query(cano['verts'])[0])
    d_fat = cKDTree(np.asarray(meshes['fat'].vertices)).query(cano['verts'])[0]
    thick_mm = np.where(d_fat < FAT_GATE_M, 1000 * d_lean, 0.0)
    return smooth_on_mesh(cano_skin, thick_mm, 3), meshes, cano, cano_skin


def fat_volume_proxy(thick_mm, mesh, mask):
    """Sum of thickness x vertex area over `mask` (litres-like units; only ratios are used)."""
    va = np.bincount(np.asarray(mesh.faces).ravel(), np.repeat(mesh.area_faces / 3, 3), minlength=len(mesh.vertices))
    return float((thick_mm * va)[mask].sum())


# SMPL parts -> the simulator's muscle groups (trunk parts split front/back at the part's joint)
GROUP_PARTS = {'legs': (1, 2, 4, 5, 7, 8, 10, 11), 'hips': (0,), 'shoulders': (13, 14), 'arms': (16, 17, 18, 19, 20, 21)}
FATIGUED_RGB = (0.30, 0.42, 0.80)
READINESS_FULL_COLOUR = 0.5      # readiness at or below this is drawn fully in the fatigued colour


def lean_groups(lean_verts, cano):
    """Muscle group name per canonical lean vertex (None: head, neck, hands, feet beyond the groups)."""
    from scipy.spatial import cKDTree
    part = cano['lbs_weights'].argmax(1)[cKDTree(cano['verts']).query(lean_verts)[1]]
    J = cano['joints']
    out = np.array([None] * len(lean_verts), dtype=object)
    for g, ps in GROUP_PARTS.items():
        out[np.isin(part, ps)] = g
    near_shoulder = np.isin(part, (16, 17)) & (np.minimum(np.linalg.norm(lean_verts - J[16], axis=1),
                                                         np.linalg.norm(lean_verts - J[17], axis=1)) < 0.10)
    out[near_shoulder] = 'shoulders'
    for p_ in (3, 6, 9):                                     # spine1-3: SMPL faces +z in its canonical pose
        m = part == p_
        front = lean_verts[:, 2] > J[p_, 2]
        out[m & ~front] = 'back'
        out[m & front] = 'chest' if p_ == 9 else 'core'
    return out


PLAIN_PARTS = [15, 7, 8, 10, 11, 20, 21, 22, 23]  # SMPL head, ankles/feet, hands: shown as plain skin in the fat map


def smooth_on_mesh(mesh, values, iters):
    import scipy.sparse as sp
    e = np.asarray(mesh.edges_unique)
    nv = len(mesh.vertices)
    A = sp.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(nv, nv)).tocsr()
    A = A + sp.identity(nv, format='csr')
    A = sp.diags(1.0 / np.asarray(A.sum(1)).ravel()) @ A
    for _ in range(iters):
        values = A @ values
    return values


def pose_tissue(hit, mesh, so):
    """HIT's pose_unposed_tissue_mesh, returning (vertices, faces) without trimesh's vertex merging (which can drop
    a vertex and break per-vertex arrays)."""
    import torch
    from hit.model.deformer import skinning as sk
    from hit.utils.tensors import cond_create
    hm = hit.hl.hit_model
    cond = cond_create(so.betas, so.body_pose, hm.generator, hm.smpl)
    x_s = torch.as_tensor(np.asarray(mesh.vertices), dtype=torch.float32, device=so.betas.device)[None]
    x_c = hm.deformer.disp_network(x_s, cond) + x_s
    w = hm.deformer.query_weights(x_c, {'latent': cond['lbs'], 'betas': cond['betas'] * 0})
    xd = sk(x_s[0], w[0], so.tfs, inverse=False)
    return xd.detach().cpu().numpy().astype(float), np.asarray(mesh.faces)


OTHER_PARTS = [12, 15] + list(range(16, 24))     # SMPL neck, head and arms: no tape prediction, left as HIT has them


def tape_fat_factor(fat_mesh, cano, factors, smooth_iters=30):
    """Per fat-layer vertex: the tape model's leg or trunk factor (tape_tissue.py), 1 on the head and arms.

    Each vertex takes the body part of its nearest canonical SMPL vertex; legs and trunk are split at the hip level
    as in the NHANES test. The factor is then averaged over mesh neighbours so there is no seam at the boundaries."""
    import scipy.sparse as sp
    from scipy.spatial import cKDTree
    v = np.asarray(fat_mesh.vertices)
    near = cKDTree(cano['verts']).query(v)[1]
    part = cano['lbs_weights'][near].argmax(1)
    reg = ht.region_of(v, cano['joints'])
    f = np.ones(len(v))
    body = ~np.isin(part, OTHER_PARTS)
    f[body & (reg == 0)] = factors['legs']
    f[body & (reg == 1)] = factors['trunk']
    e = np.asarray(fat_mesh.edges_unique)
    A = sp.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])),
                      shape=(len(v), len(v))).tocsr()
    A = A + sp.identity(len(v), format='csr')
    A = sp.diags(1.0 / np.asarray(A.sum(1)).ravel()) @ A
    for _ in range(smooth_iters):
        f = A @ f
    return f, {'legs': int((body & (reg == 0)).sum()), 'trunk': int((body & (reg == 1)).sum()),
               'head_arms': int((~body | (reg < 0)).sum())}


LIFT_RAMP_M = (0.15, 0.30)       # heights below 0.15 m are noise (sit-to-stand reads up to 0.16 m with the feet down)
HSMR_FOCAL_PX = 5000.0           # HSMR's demo places the person with this focal length on the full image
PHONE_FOCAL_OF_LONG_SIDE = 0.71  # LabValidation's iPhones: 913 px on 1280 x 720; typical phone main camera
CALCANEI = (4, 9)                # SKEL bones calcn_r, calcn_l


def gravity_rotation(bone_R):
    """Rotation taking the camera frame to a gravity-aligned one (camera y down, so world up -> (0, -1, 0)).

    World up = the median heel-bone up axis (SKEL rest pose is y-up) over all frames: feet are flat on the ground most
    of the time. LabValidation's cameras come out tilted 7-16 degrees; without this the body and the floor render
    tilted."""
    ups = np.concatenate([bone_R[:, c] @ np.array([0.0, 1.0, 0.0]) for c in CALCANEI])
    ups /= np.linalg.norm(ups, axis=1)[:, None]
    up = np.median(ups, 0)
    up /= np.linalg.norm(up)
    target = np.array([0.0, -1.0, 0.0])
    v, c = np.cross(up, target), float(up @ target)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3), 0.0
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c), float(np.degrees(np.arccos(np.clip(c, -1, 1))))


def heights_from_track(seq_path, frames, skin, Rg=np.eye(3), focal_px=None):
    """Height of the lowest skin point above the floor per frame, from HSMR's camera-frame pelvis track.

    `skin` is already gravity-aligned (`Rg`). The pelvis track is rotated the same way after its depth is rescaled
    from HSMR's 5000 px focal length to the camera's (`focal_px`): with 5000 px the depth is ~5x too large, and on a
    tilted camera walking towards it reads as rising. Floor = the 5th percentile over the clip; median of 5 frames;
    ramped in between 0.15 and 0.30 m so squats and sit-to-stand stay down. Informal check against mocap box
    heights (0.37, 0.40, 0.39 m; subjects 5, 2, 9): 0.36, 0.50, 0.36 m (camera-y only, no focal fix: 0.51, 0.57, 0.50)."""
    from scipy.ndimage import median_filter
    d = np.load(seq_path)
    pos = np.searchsorted(d['frame_index'], frames['frame_index'][:len(skin)])
    p = d['joints'][pos, 0].astype(float).copy()
    if focal_px:
        p[:, 2] *= focal_px / HSMR_FOCAL_PX
    p = p @ Rg.T
    h = -(skin[:, :, 1].max(1) + p[:, 1])
    h = median_filter(h - np.percentile(h, 5), size=5, mode='nearest')
    lo, hi = LIFT_RAMP_M
    w = np.clip((h - lo) / (hi - lo), 0, 1)
    return np.clip(h, 0, None) * w


PROP_RGBA = (0.62, 0.60, 0.56, 1.0)
PROP_FADE_FRAMES = 8
PROP_FAT_PANEL_ALPHA = 0.3


def _block(centre_xz, top, lateral, width, depth, bottom=0.0):
    """A block from `bottom` to `top` (GL y), `width` along the person's `lateral` (x-z unit vector), `depth` along
    their facing direction."""
    import trimesh
    lat = np.array([lateral[0], 0.0, lateral[1]])
    fwd = np.cross(lat, [0.0, 1.0, 0.0])
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2] = lat, [0, 1, 0], fwd
    T[:3, 3] = [centre_xz[0], (top + bottom) / 2, centre_xz[1]]
    return trimesh.creation.box(extents=[width, top - bottom, depth], transform=T)


def _chair(centre_xz, top, lateral, width, depth, slab=0.05, leg=0.04):
    """A seat slab on four legs (open underneath, so the skeleton's legs stay visible)."""
    import trimesh
    lat2 = np.asarray(lateral, float)
    fwd2 = np.array([-lat2[1], lat2[0]])
    parts = [_block(centre_xz, top, lat2, width, depth, bottom=top - slab)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            c = centre_xz + lat2 * sx * (width - leg) / 2 + fwd2 * sz * (depth - leg) / 2
            parts.append(_block(c, top - slab, lat2, leg, leg))
    return trimesh.util.concatenate(parts)


def props_from_motion(kind, G, part, lift):
    """A box (drop jump) or a seat (sit-to-stand) placed from the motion itself; `G` = skin per frame in GL
    coordinates with the floor at y 0. Returns (mesh, per-frame opacity) or None.

    Box: the clip starts with the feet lifted (on the box); its top is the height they are drawn at there, under the
    feet; it fades out once they leave it, because forward travel is not tracked (the body is drawn in place, so it
    would land on a fixed box). Seat: under the buttocks in the most seated frames; shown throughout. The body is not moved to touch either."""
    n = len(G)
    hips = G[:, part == 1].mean(1) - G[:, part == 2].mean(1)          # SMPL 1 = left thigh, 2 = right thigh
    lat = np.median(hips[:, [0, 2]], 0)
    lat /= np.linalg.norm(lat)
    if kind == 'box':
        on = lift > 0.05
        if not on[0]:
            return None
        k = int(np.argmin(on)) if not on.all() else n
        feet = np.isin(part, [7, 8, 10, 11])
        xz = np.median(G[:k][:, feet][:, :, [0, 2]].reshape(-1, 2), 0)
        alpha = np.clip(1 - (np.arange(n) - k) / PROP_FADE_FRAMES, 0, 1)
        return _block(xz, float(np.median(lift[:k])), lat, 0.55, 0.45), alpha
    if kind == 'chair':
        # the seat under the buttocks: top = their lowest point, back edge = their back, in the 15 % lowest-pelvis
        # frames (LabValidation mocap: hip centre 0.60 m seated, so a seat near 0.5 m; the thighs slope lower
        # towards the knees in the video poses and dip into the seat's front)
        pv = part == 0
        pel = G[:, pv, 1].mean(1)
        seated = np.flatnonzero(pel <= np.percentile(pel, 15))
        fwd = np.array([-lat[1], lat[0]])            # cross(lateral, up) in the x-z plane: the facing direction
        top = float(np.median([G[f][pv][:, 1].min() for f in seated]))
        backs = []
        for f in seated:
            xz = G[f][pv][:, [0, 2]]
            c = xz.mean(0)
            backs.append(c + fwd * np.percentile((xz - c) @ fwd, 5))
        depth = 0.38
        return _chair(np.median(backs, 0) + fwd * depth / 2, top, lat, 0.45, depth), np.ones(n)
    raise ValueError(kind)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--person', required=True)
    ap.add_argument('--frames', required=True)
    ap.add_argument('--video', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--size', type=int, default=720, help='output height in pixels')
    ap.add_argument('--max-frames', type=int)
    ap.add_argument('--tape', help='tape_tissue.json: scale the fat layer by the tape model (legs, trunk)')
    ap.add_argument('--skeleton-view', type=float, default=-45.0,
                    help='skeleton panel camera, degrees around the vertical from the person\'s front (negative: '
                         "towards the person's right, the skeleton side; shows knee and hip flexion)")
    ap.add_argument('--seq', help='HSMR skel_seq.npz: vertical moves (box, jump) from its camera track')
    ap.add_argument('--prop', choices=['none', 'box', 'chair'], default='none',
                    help='draw a box (drop jump, start on it) or a seat (sit-to-stand), placed from the motion')
    ap.add_argument('--focal-px', type=float, help='camera focal length in pixels (default: 0.71 x the long side, '
                    'a typical phone main camera); used for vertical moves only')
    ap.add_argument('--no-level', action='store_true', help='keep the camera tilt (do not align the floor to the heels)')
    ap.add_argument('--sim', help='lifestyle_sim result JSON: fat amount and muscle recovery on --sim-day')
    ap.add_argument('--sim-day', type=int, help='day of the simulated plan (default: the last)')
    ap.add_argument('--sim-ref-person', help="person.json at the plan's start (its fat layer is the reference)")
    ap.add_argument('--tag', default='', help='short label drawn on the fat panel (e.g. which tape input)')
    a = ap.parse_args()
    os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')
    import cv2
    import imageio.v2 as imageio
    import pyrender
    import torch
    import trimesh

    t0 = time.time()
    person = json.load(open(a.person))
    fr = np.load(a.frames)
    skin = fr['skin']
    n = len(skin) if a.max_frames is None else min(len(skin), a.max_frames)
    skin = skin[:n]
    Rg, tilt = (np.eye(3), 0.0) if a.no_level else gravity_rotation(fr['bone_R'][:n])
    skin = skin @ Rg.T
    focal = a.focal_px
    if a.seq and not focal:
        c = cv2.VideoCapture(a.video)
        focal = PHONE_FOCAL_OF_LONG_SIDE * max(c.get(cv2.CAP_PROP_FRAME_WIDTH), c.get(cv2.CAP_PROP_FRAME_HEIGHT))
        c.release()
    print(f'camera tilt {tilt:.1f} deg removed, focal {focal} px', flush=True)
    lift = heights_from_track(a.seq, fr, skin, Rg, focal) if a.seq else np.zeros(n)
    hit = ht.Hit(person['gender'], compression=False)
    thick_mm, meshes, cano, cano_skin = skin_fat_thickness(hit, person['betas'])
    tape = json.load(open(a.tape)) if a.tape else None
    print(f'tissue surfaces {time.time() - t0:.0f}s', {k: len(m.vertices) for k, m in meshes.items()}, flush=True)
    # fat map on the person's own skin (SMPL, so no holes or fragments); head, hands and feet shown plain
    from matplotlib import colormaps
    faces = np.asarray(hit.hl.smpl.faces, dtype=np.int64)
    part = cano['lbs_weights'].argmax(1)
    plain = np.isin(part, PLAIN_PARTS)
    prop = None
    if a.prop != 'none':
        G = skin @ TO_GL.T
        G[:, :, 1] -= (G[:, :, 1].min(1) - lift)[:, None]
        prop = props_from_motion(a.prop, G, part, lift)
        print('prop', a.prop, 'none placed' if prop is None else
              f'top {prop[0].bounds[1][1]:.2f} m, shown {int((prop[1] > 0).sum())} frames', flush=True)
    cmap = colormaps['YlOrRd']
    tape_counts = None
    sim, lean_rgba = None, None
    if a.sim:                    # lifestyle_sim result: fat amount on day N, recovery colours
        res = json.load(open(a.sim))
        nd = len(res['band']['fat_kg']['p50'])
        day = min(a.sim_day or nd, nd)
        f0, fN = res['start']['fat_kg'], res['band']['fat_kg']['p50'][day - 1]
        ref = json.load(open(a.sim_ref_person)) if a.sim_ref_person else person
        thick_ref, _, _, skin_ref = skin_fat_thickness(hit, ref['betas']) if a.sim_ref_person else (thick_mm, 0, 0, cano_skin)
        body = ~plain
        # this body's HIT fat layer, scaled so its volume changes from the start by the simulated fat ratio
        k = (fN / f0) * fat_volume_proxy(thick_ref, skin_ref, body) / fat_volume_proxy(thick_mm, cano_skin, body)
        thick_mm = thick_mm * k
        ready = {g: res['band']['readiness'][g]['p50'][day - 1] for g in res['band']['readiness']}
        groups = lean_groups(np.asarray(meshes['lean'].vertices), cano)
        r = np.array([ready.get(g, 1.0) if g is not None else 1.0 for g in groups])
        t = np.clip((1 - r) / (1 - READINESS_FULL_COLOUR), 0, 1)[:, None]
        lean_srgb = (1 - t) * np.array(COLOURS['lean'][:3]) + t * np.array(FATIGUED_RGB)
        lean_rgba = linear(np.concatenate([lean_srgb, np.ones((len(r), 1))], 1).astype(np.float32))
        b_ = res['band']
        sim = dict(day=day, fat_kg=fN, fat_p10=b_['fat_kg']['p10'][day - 1], fat_p90=b_['fat_kg']['p90'][day - 1],
                   ffm_kg=b_['ffm_kg']['p50'][day - 1], start_fat_kg=f0, start_ffm_kg=res['start']['ffm_kg'],
                   thickness_scale=float(k), readiness=ready, mode=res.get('mode'))
        print('simulation day', day, {kk: round(v, 3) if isinstance(v, float) else v for kk, v in sim.items()
                                      if kk != 'readiness'}, flush=True)
    if tape:                     # the local thickness scaled region by region (display only; shape kept)
        fac, tape_counts = tape_fat_factor(cano_skin, cano, tape['fat_factor'], smooth_iters=10)
        thick_mm = thick_mm * fac
    fat_srgb = cmap(np.clip(thick_mm / FAT_MAX_MM, 0, 1)).astype(np.float32)
    fat_srgb[plain] = SKIN_RGBA
    fat_rgba = linear(fat_srgb)
    fit = fit_smpl_poses(hit, person['betas'], skin)
    print(f'pose fit {time.time() - t0:.0f}s, vertex RMS median {np.median(fit["rms_mm"]):.1f} mm, '
          f'max {fit["rms_mm"].max():.1f} mm', flush=True)

    b = torch.tensor(np.asarray(person['betas'], np.float32)[None], device=hit.device)
    bones_rest, bones_f, bone_of, bone_ids = fr['bones_rest_v'], fr['bones_f'], fr['bone_of_vertex'], fr['bone_ids']
    slot = {int(bid): k for k, bid in enumerate(bone_ids)}
    vslot = np.array([slot[int(x)] for x in bone_of])

    def frame_meshes(f):
        go = torch.tensor(fit['global_orient'][f][None], device=hit.device)
        bp = torch.tensor(fit['body_pose'][f][None], device=hit.device)
        tr = torch.tensor(fit['transl'][f][None], device=hit.device)
        with torch.no_grad():
            so = hit.hl.smpl.forward(betas=b, body_pose=bp, global_orient=go, transl=tr)
            posed = {'lean': pose_tissue(hit, meshes['lean'], so)}
        R, t = fr['bone_R'][f][vslot], fr['bone_t'][f][vslot]
        bv = (np.einsum('vij,vj->vi', R, bones_rest) + t) @ Rg.T
        out = {'bone': (bv, bones_f)}
        out.update(posed)
        out['skin'] = (so.vertices[0].cpu().numpy().astype(float), faces)
        # the lean tissue only on the person's left side, so the skeleton shows on the right
        j = so.joints[0].cpu().numpy()
        lat = j[1] - j[2]                                   # SMPL: 1 = left hip, 2 = right hip
        lat /= np.linalg.norm(lat)
        lv, lf = out['lean']
        keep = ((lv[lf].mean(1) - j[0]) @ lat) > 0
        out['lean_half'] = (lv, lf[keep])
        floor = (skin[f] @ TO_GL.T)[:, 1].min() - lift[f]
        return {k: ((v @ TO_GL.T) - [0, floor, 0], fa) for k, (v, fa) in out.items()}

    # fixed camera framing all frames: centre on the mean body, distance to fit the standing height
    allv = np.concatenate([(skin[f] @ TO_GL.T) - [0, (skin[f] @ TO_GL.T)[:, 1].min() - lift[f], 0]
                           for f in range(0, n, max(1, n // 20))] + [np.zeros((1, 3))])
    centre = (allv.min(0) + allv.max(0)) / 2
    extent = float(max(allv.max(0)[1] - allv.min(0)[1], 1.0))
    W, H = int(a.size * 0.55), a.size
    yfov = np.radians(35)
    dist = 0.6 * extent / np.tan(yfov / 2)
    def orbit(deg):              # camera on a circle around the body's vertical axis; 0 = the video camera's side
        t = np.radians(deg)
        R = np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])
        P = np.eye(4)
        P[:3, :3] = R
        P[:3, 3] = centre + R @ [0, 0, dist]
        return P
    # panels follow the person, not the camera: the fat map faces them, the skeleton is 45 deg to their right
    Gl = skin @ TO_GL.T
    lat = np.median(Gl[:, part == 1].mean(1) - Gl[:, part == 2].mean(1), 0)   # SMPL 1 = left thigh, 2 = right
    face = np.cross(lat, [0.0, 1.0, 0.0])
    facing_deg = float(np.degrees(np.arctan2(face[0], face[2])))
    cam_front, cam_side = orbit(facing_deg), orbit(facing_deg + a.skeleton_view)
    print(f'person faces {facing_deg:+.0f} deg from the video camera', flush=True)
    renderer = pyrender.OffscreenRenderer(W, H)
    mats = {k: pyrender.MetallicRoughnessMaterial(baseColorFactor=linear(c), metallicFactor=0.0, roughnessFactor=0.8,
                                                  doubleSided=True)
            for k, c in list(COLOURS.items()) + [('skin', SKIN_RGBA)]}

    fx, fz = centre[0], centre[2]
    floor_mesh = pyrender.Mesh.from_trimesh(
        trimesh.Trimesh([[fx - 0.6, 0, fz - 0.4], [fx + 0.6, 0, fz - 0.4], [fx + 0.6, 0, fz + 0.4], [fx - 0.6, 0, fz + 0.4]],
                        [[0, 2, 1], [0, 3, 2]], process=False),
        material=pyrender.MetallicRoughnessMaterial(baseColorFactor=(0, 0, 0, 1.0), emissiveFactor=linear((0.86, 0.86, 0.86, 1.0))[:3], metallicFactor=0.0,
                                                    roughnessFactor=1.0, doubleSided=True))

    def render(ms, panel, f):
        scene = pyrender.Scene(bg_color=(1.0, 1.0, 1.0, 1.0), ambient_light=(0.45, 0.45, 0.45))
        scene.add(floor_mesh)
        if prop is not None and prop[1][f] > 0:
            al = float(prop[1][f]) * (1.0 if panel == 'muscle' else PROP_FAT_PANEL_ALPHA)   # see-through over the fat map
            scene.add(pyrender.Mesh.from_trimesh(prop[0], smooth=False, material=pyrender.MetallicRoughnessMaterial(
                baseColorFactor=linear(PROP_RGBA[:3] + (al,)), metallicFactor=0.0, roughnessFactor=1.0,
                alphaMode='BLEND' if al < 1 else 'OPAQUE')))
        if panel == 'muscle':                             # bones, and the lean tissue on the left half
            for k, mk in (('bone', 'bone'), ('lean_half', 'lean')):
                v, fa = ms[k]
                if k == 'lean_half' and lean_rgba is not None:       # coloured by recovery
                    nrm = trimesh.Trimesh(v, fa, process=False).vertex_normals
                    scene.add(pyrender.Mesh([pyrender.Primitive(
                        positions=v.astype(np.float32), normals=nrm.astype(np.float32),
                        indices=fa.astype(np.uint32), color_0=lean_rgba,
                        material=pyrender.MetallicRoughnessMaterial(metallicFactor=0.0, roughnessFactor=0.8,
                                                                    doubleSided=True))]))
                    continue
                scene.add(pyrender.Mesh.from_trimesh(trimesh.Trimesh(v, fa, process=False), material=mats[mk],
                                                     smooth=True))
        else:                                             # the skin, coloured by the fat thickness under it
            v, fa = ms['skin']
            nrm = trimesh.Trimesh(v, fa, process=False).vertex_normals
            prim = pyrender.Primitive(positions=v.astype(np.float32), normals=nrm.astype(np.float32),
                                      indices=fa.astype(np.uint32), color_0=fat_rgba,
                                      material=pyrender.MetallicRoughnessMaterial(metallicFactor=0.0,
                                                                                  roughnessFactor=0.9,
                                                                                  doubleSided=True))
            scene.add(pyrender.Mesh([prim]))
        cam_pose = cam_side if panel == 'muscle' else cam_front
        scene.add(pyrender.PerspectiveCamera(yfov=yfov, aspectRatio=W / H), pose=cam_pose)
        scene.add(pyrender.DirectionalLight(intensity=3.0), pose=cam_pose)
        col, _ = renderer.render(scene)
        return col[..., :3]

    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        raise SystemExit(f'cannot open video {a.video}')
    fidx = fr['frame_index'][:n]
    fps = float(fr['fps'])
    writer = imageio.get_writer(a.out, fps=fps, codec='libx264', quality=7, macro_block_size=8)
    cur, img = -1, None
    mid = n // 2
    for f in range(n):
        while cur < fidx[f]:
            ok, im = cap.read()
            if not ok:
                break
            cur += 1
            img = im
        ms = frame_meshes(f)
        mus, fatp = (np.ascontiguousarray(render(ms, p, f), dtype=np.uint8).copy() for p in ('muscle', 'fat'))
        left = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) if img is not None else np.full((H, H, 3), 255, np.uint8)
        left = cv2.resize(left, (int(left.shape[1] * H / left.shape[0]), H))
        put = lambda im, txt, y, sc=0.55: cv2.putText(im, txt, (10, y), cv2.FONT_HERSHEY_SIMPLEX, sc, (30, 30, 30), 1,
                                                       cv2.LINE_AA)
        put(mus, 'skeleton + lean tissue (one side)', 24)
        put(mus, 'lean = muscle, organs, visceral fat', 44, 0.42)
        if a.skeleton_view:
            put(mus, f'seen {abs(a.skeleton_view):.0f} deg to the person\'s {"right" if a.skeleton_view < 0 else "left"}', 62, 0.42)
        if lift.max() > 0:
            put(mus, 'heights from video: approximate', 80, 0.42)
        put(fatp, 'subcutaneous fat thickness', 24)
        if tape:
            ff = tape['fat_factor']
            put(fatp, 'legs/trunk: ' + tape.get('label', 'estimated from tape measurements'), 44, 0.42)
            put(fatp, f'vs people of the same sex, height, weight:', H - 96, 0.42)
            put(fatp, f'trunk fat {100 * (ff["trunk"] - 1):+.0f} %   leg fat {100 * (ff["legs"] - 1):+.0f} %', H - 76, 0.42)
            if tape.get('source', 'tape') == 'tape':
                put(fatp, '(NHANES model; real differences are larger)', H - 56, 0.38)
        if sim:
            put(fatp, f'simulated plan, day {sim["day"]} ({sim["mode"]} intake)', 44, 0.42)
            put(fatp, f'fat {sim["fat_kg"]:.1f} kg (10-90 %: {sim["fat_p10"]:.1f}-{sim["fat_p90"]:.1f}), '
                      f'start {sim["start_fat_kg"]:.1f}', H - 76, 0.42)
            put(fatp, f'fat-free {sim["ffm_kg"]:.1f} kg, start {sim["start_ffm_kg"]:.1f}', H - 56, 0.42)
            put(mus, f'muscle colour: recovery on day {sim["day"]}', 98, 0.42)
            put(mus, 'red = recovered, blue = fatigued (assumption)', 116, 0.42)
        if a.tag:
            put(fatp, a.tag, H - 34, 0.42)
        bar = (cmap(np.linspace(1, 0, 200))[:, :3] * 255).astype(np.uint8)      # sRGB, drawn directly
        fatp[60:260, W - 34:W - 20] = bar[:, None, :]
        put_r = lambda txt, y: cv2.putText(fatp, txt, (W - 92, y), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (30, 30, 30), 1,
                                           cv2.LINE_AA)
        put_r(f'{FAT_MAX_MM:.0f}+ mm', 70)
        put_r('0 mm', 260)
        frame = np.ascontiguousarray(np.concatenate([left, mus, fatp], 1))
        foot = ('Fat: HIT layout, leg/trunk amount ' + ('from DXA' if tape.get('source') == 'dxa' else
                'from tape (NHANES model) - estimate, not a scan')) if tape else 'Estimate from body shape, height and mass (HIT model, Tier C) - not a measurement'
        if sim:
            foot = 'Simulation (prototype, Tier C): body mass and fat amount from the plan; layout from HIT - not a prediction for this person'
        cv2.putText(frame, foot,
                    (left.shape[1] + 10, H - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 60, 60), 1, cv2.LINE_AA)
        frame = frame[:, : frame.shape[1] // 8 * 8]
        writer.append_data(frame)
        if f == mid:
            stem = os.path.splitext(a.out)[0]
            imageio.imwrite(stem + '_mid.png', frame)
            scene = trimesh.Scene()
            for k, (v, fa) in ms.items():
                m = trimesh.Trimesh(v, fa, process=False)
                if k == 'skin':
                    m.visual.vertex_colors = (fat_srgb * 255).astype(np.uint8)
                elif k == 'lean_half':
                    continue
                else:
                    m.visual.face_colors = (np.array(COLOURS[k]) * 255).astype(np.uint8)
                scene.add_geometry(m, node_name=k)
            scene.export(stem + '_mid.glb')
        if f % 50 == 0:
            print(f'frame {f}/{n} {time.time() - t0:.0f}s', flush=True)
    writer.close()
    json.dump({'frames': n, 'fps': fps, 'pose_fit_rms_mm': {'median': float(np.median(fit['rms_mm'])),
                                                            'p95': float(np.percentile(fit['rms_mm'], 95)),
                                                            'max': float(fit['rms_mm'].max())},
               'tissue_vertices': {k: len(m.vertices) for k, m in meshes.items()},
               'fat_thickness_mm_skin_p50_p95': [float(np.percentile(thick_mm[thick_mm > 2], 50)),
                                                  float(np.percentile(thick_mm[thick_mm > 2], 95))],
               'tape': None if not tape else {'file': os.path.abspath(a.tape), 'fat_factor': tape['fat_factor'],
                                              'vertices_per_region': tape_counts, 'warnings': tape['warnings']},
               'prop': None if prop is None else {'kind': a.prop, 'top_m': float(prop[0].bounds[1][1]),
                                                  'frames_shown': int((prop[1] > 0).sum())},
               'sim': sim,
               'camera_tilt_deg': tilt, 'person_facing_deg_from_camera': facing_deg, 'focal_px': focal,
               'lift_m_max': float(lift.max()), 'lifted_frames': int((lift > 0).sum()),
               'seconds': time.time() - t0}, open(os.path.splitext(a.out)[0] + '_info.json', 'w'), indent=1)
    print(f'done {time.time() - t0:.0f}s -> {a.out}')


if __name__ == '__main__':
    main()
