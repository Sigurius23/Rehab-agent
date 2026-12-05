"""Step 1 of the tissue animation (HSMR environment): the person's SKEL skin and bones for every valid frame.

    python skel_frames.py --seq skel_seq.npz --person person.json --skel-dir <folder with skel_*.pkl> --out frames.npz

`person.json` (from `person_shape.py`) holds the sex and the person's shape parameters in that sex's SMPL space;
SKEL's skin is SMPL of the same sex (checked: template and 10 shape directions identical), so HSMR's poses drive
the person's own body. The root is not translated (HSMR's translation is in an uncalibrated camera frame).

Output (float32): skin (N, 6890, 3); bones as a rest mesh plus one rigid transform per bone per frame
(bones_rest_v, bones_f, bone_of_vertex, bone_R (N, B, 3, 3), bone_t (N, B, 3)); frame_index and fps from the sequence.
"""
from __future__ import annotations

import argparse
import json

import numpy as np


def kabsch(X, Y):
    """Rigid R, t with Y ~ X @ R.T + t."""
    mx, my = X.mean(0), Y.mean(0)
    U, _, Vt = np.linalg.svd((X - mx).T @ (Y - my))
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1, 1, d]) @ U.T
    return R, my - mx @ R.T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seq', required=True)
    ap.add_argument('--person', required=True)
    ap.add_argument('--skel-dir', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--device', default='cuda:0')
    a = ap.parse_args()
    import torch
    from skel.skel_model import SKEL

    person = json.load(open(a.person))
    d = np.load(a.seq)
    valid = d['valid']
    poses = d['skel_poses'][valid]
    model = SKEL(gender=person['gender'], model_path=a.skel_dir).to(a.device).eval()
    betas = torch.tensor(person['betas'], dtype=torch.float32, device=a.device)[None]

    def run(p):
        p = torch.as_tensor(p, dtype=torch.float32, device=a.device)
        with torch.no_grad():
            o = model(poses=p, betas=betas.expand(len(p), -1), trans=torch.zeros(len(p), 3, device=a.device),
                      skelmesh=True)
        return o.skin_verts.cpu().numpy(), o.skel_verts.cpu().numpy()

    _, rest = run(np.zeros((1, poses.shape[1])))
    rest = rest[0]
    w = model.skel_weights_rigid
    w = w.to_dense() if getattr(w, 'is_sparse', False) else w
    bone_of = w.cpu().numpy().argmax(1).astype(np.int16)
    bones = np.unique(bone_of)
    skins, Rs, ts = [], [], []
    for i in range(0, len(poses), 64):
        sk, sv = run(poses[i:i + 64])
        skins.append(sk.astype(np.float32))
        R = np.zeros((len(sv), len(bones), 3, 3), np.float32)
        t = np.zeros((len(sv), len(bones), 3), np.float32)
        for k, b in enumerate(bones):
            m = bone_of == b
            for f in range(len(sv)):
                R[f, k], t[f, k] = kabsch(rest[m], sv[f][m])
        Rs.append(R)
        ts.append(t)
    skin, R, t = np.concatenate(skins), np.concatenate(Rs), np.concatenate(ts)
    # how rigid the bones really are: the worst reconstruction error over a few frames
    _, sv = run(poses[:3])
    err = max(float(np.abs(rest[bone_of == b] @ R[f, k].T + t[f, k] - sv[f][bone_of == b]).max())
              for f in range(len(sv)) for k, b in enumerate(bones))
    np.savez_compressed(a.out, skin=skin, bones_rest_v=rest.astype(np.float32),
                        bones_f=model.skel_f.cpu().numpy().astype(np.int32), bone_of_vertex=bone_of,
                        bone_ids=bones.astype(np.int16), bone_R=R, bone_t=t,
                        frame_index=d['frame_index'][valid], fps=d['fps'])
    print(f'{len(skin)} frames, {len(bones)} bones, rigid-bone max error {1000 * err:.2f} mm')


if __name__ == '__main__':
    main()
