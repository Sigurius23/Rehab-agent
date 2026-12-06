"""Step 2 of the tissue animation (HIT environment): fat and lean tissue on the skeleton, beside the video.

    PYOPENGL_PLATFORM=egl python render.py --person person.json --frames frames.npz --video in.avi --out clip.mp4

1. HIT (no lying compression) makes the person's subcutaneous-fat and lean-tissue surfaces in its canonical pose.
2. Per frame, an SMPL pose of the person's own body is fitted to SKEL's skin (same sex, same shape, same topology),
   and HIT's own skinning poses the tissue surfaces with it.
3. SKEL's bones are drawn from their per-frame rigid transforms. Feet are kept on a floor: each frame is shifted so
   its lowest skin point sits at floor level (wrong during the flight phase of a jump).

Writes the MP4 (H.264 through imageio-ffmpeg), a PNG of the middle frame, a GLB of that frame for a 3D viewer, and
a JSON with the fit residuals. With --tape (tape_tissue.py), the fat layer's thickness in the legs and the trunk is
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
    for name, ci in (('lean', 1), ('fat', 2)):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--person', required=True)
    ap.add_argument('--frames', required=True)
    ap.add_argument('--video', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--size', type=int, default=720, help='output height in pixels')
    ap.add_argument('--max-frames', type=int)
    ap.add_argument('--tape', help='tape_tissue.json: scale the fat layer by the tape model (legs, trunk)')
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
    hit = ht.Hit(person['gender'], compression=False)
    meshes, cano = tissue_meshes(hit, person['betas'])
    tape = json.load(open(a.tape)) if a.tape else None
    print(f'tissue surfaces {time.time() - t0:.0f}s', {k: len(m.vertices) for k, m in meshes.items()}, flush=True)
    # fat map: each point of the fat layer coloured by its distance to the lean tissue (the layer's local thickness
    # on the outer surface; ~0 on the inner surface, which the opaque outer surface hides)
    from matplotlib import colormaps
    from scipy.spatial import cKDTree
    thick_mm = 1000 * cKDTree(np.asarray(meshes['lean'].vertices)).query(np.asarray(meshes['fat'].vertices))[0]
    cmap = colormaps['YlOrRd']
    tape_counts = None
    if tape:                     # the fat layer's local thickness scaled region by region (display only; shape kept)
        fac, tape_counts = tape_fat_factor(meshes['fat'], cano, tape['fat_factor'])
        thick_mm = thick_mm * fac
    fat_srgb = cmap(np.clip(thick_mm / FAT_MAX_MM, 0, 1)).astype(np.float32)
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
            posed = {k: hit.hl.hit_model.pose_unposed_tissue_mesh(m, so) for k, m in meshes.items()}
        R, t = fr['bone_R'][f][vslot], fr['bone_t'][f][vslot]
        bv = np.einsum('vij,vj->vi', R, bones_rest) + t
        out = {'bone': (bv, bones_f)}
        out.update({k: (np.asarray(m.vertices), np.asarray(m.faces)) for k, m in posed.items()})
        # the skin, 12 mm inside the surface, fills gaps where the fat layer is too thin to be extracted (HIT's fat
        # surface can sit a few mm inside SMPL's skin, so a shallower underlay would cover it)
        sk = trimesh.Trimesh(so.vertices[0].cpu().numpy(), hit.hl.smpl.faces, process=False)
        out['skin'] = (np.asarray(sk.vertices) - 0.012 * np.asarray(sk.vertex_normals), np.asarray(sk.faces))
        # the lean tissue only on the person's left side, so the skeleton shows on the right
        j = so.joints[0].cpu().numpy()
        lat = j[1] - j[2]                                   # SMPL: 1 = left hip, 2 = right hip
        lat /= np.linalg.norm(lat)
        lv, lf = out['lean']
        keep = ((lv[lf].mean(1) - j[0]) @ lat) > 0
        out['lean_half'] = (lv, lf[keep])
        floor = (skin[f] @ TO_GL.T)[:, 1].min()
        return {k: ((v @ TO_GL.T) - [0, floor, 0], fa) for k, (v, fa) in out.items()}

    # fixed camera framing all frames: centre on the mean body, distance to fit the standing height
    allv = np.concatenate([(skin[f] @ TO_GL.T) - [0, (skin[f] @ TO_GL.T)[:, 1].min(), 0] for f in range(0, n, max(1, n // 20))])
    centre = (allv.min(0) + allv.max(0)) / 2
    extent = float(max(allv.max(0)[1] - allv.min(0)[1], 1.0))
    W, H = int(a.size * 0.55), a.size
    yfov = np.radians(35)
    dist = 0.6 * extent / np.tan(yfov / 2)
    cam_pose = np.eye(4)
    cam_pose[:3, 3] = centre + [0, 0, dist]
    renderer = pyrender.OffscreenRenderer(W, H)
    mats = {k: pyrender.MetallicRoughnessMaterial(baseColorFactor=linear(c), metallicFactor=0.0, roughnessFactor=0.8,
                                                  doubleSided=True)
            for k, c in list(COLOURS.items()) + [('skin', SKIN_RGBA)]}

    def render(ms, panel):
        scene = pyrender.Scene(bg_color=(1.0, 1.0, 1.0, 1.0), ambient_light=(0.45, 0.45, 0.45))
        if panel == 'muscle':                             # bones, and the lean tissue on the left half
            for k, mk in (('bone', 'bone'), ('lean_half', 'lean')):
                v, fa = ms[k]
                scene.add(pyrender.Mesh.from_trimesh(trimesh.Trimesh(v, fa, process=False), material=mats[mk],
                                                     smooth=True))
        else:                                             # the fat layer, opaque, coloured by thickness
            v, fa = ms['skin']
            scene.add(pyrender.Mesh.from_trimesh(trimesh.Trimesh(v, fa, process=False), material=mats['skin'],
                                                 smooth=True))
            v, fa = ms['fat']
            nrm = trimesh.Trimesh(v, fa, process=False).vertex_normals
            prim = pyrender.Primitive(positions=v.astype(np.float32), normals=nrm.astype(np.float32),
                                      indices=fa.astype(np.uint32), color_0=fat_rgba,
                                      material=pyrender.MetallicRoughnessMaterial(metallicFactor=0.0,
                                                                                  roughnessFactor=0.9,
                                                                                  doubleSided=True))
            scene.add(pyrender.Mesh([prim]))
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
        mus, fatp = (np.ascontiguousarray(render(ms, p), dtype=np.uint8).copy() for p in ('muscle', 'fat'))
        left = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) if img is not None else np.full((H, H, 3), 255, np.uint8)
        left = cv2.resize(left, (int(left.shape[1] * H / left.shape[0]), H))
        put = lambda im, txt, y, sc=0.55: cv2.putText(im, txt, (10, y), cv2.FONT_HERSHEY_SIMPLEX, sc, (30, 30, 30), 1,
                                                       cv2.LINE_AA)
        put(mus, 'skeleton + lean tissue (one side)', 24)
        put(mus, 'lean = muscle, organs, visceral fat', 44, 0.42)
        put(fatp, 'subcutaneous fat thickness', 24)
        if tape:
            ff = tape['fat_factor']
            put(fatp, 'legs/trunk: ' + tape.get('label', 'estimated from tape measurements'), 44, 0.42)
            put(fatp, f'vs people of the same sex, height, weight:', H - 96, 0.42)
            put(fatp, f'trunk fat {100 * (ff["trunk"] - 1):+.0f} %   leg fat {100 * (ff["legs"] - 1):+.0f} %', H - 76, 0.42)
            if tape.get('source', 'tape') == 'tape':
                put(fatp, '(NHANES model; real differences are larger)', H - 56, 0.38)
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
                if k == 'fat':
                    m.visual.vertex_colors = (fat_srgb * 255).astype(np.uint8)
                elif k in ('skin', 'lean_half'):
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
               'fat_thickness_mm_outer_p50_p95': [float(np.percentile(thick_mm[thick_mm > 2], 50)),
                                                  float(np.percentile(thick_mm[thick_mm > 2], 95))],
               'tape': None if not tape else {'file': os.path.abspath(a.tape), 'fat_factor': tape['fat_factor'],
                                              'vertices_per_region': tape_counts, 'warnings': tape['warnings']},
               'seconds': time.time() - t0}, open(os.path.splitext(a.out)[0] + '_info.json', 'w'), indent=1)
    print(f'done {time.time() - t0:.0f}s -> {a.out}')


if __name__ == '__main__':
    main()
