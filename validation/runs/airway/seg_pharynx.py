"""Pharyngeal airway from a 3D speech MRI volume (USC 75-speaker database, .mat reconstructions), as a closed STL.

    python seg_pharynx.py VOLUME.mat --out pharynx.stl --json pharynx.json \
        --box 50 135 68 96 18 62 --seed 80 88 40 --thresh 0.12

Steps: magnitude image scaled by its 99th percentile, light smoothing, air = below `--thresh`, the air connecting the box's two x-ends
inside `--box`, at the lowest threshold from `--thresh` upwards that gives such a path (voxel ranges x0 x1 y0 y1 z0 z1; the box keeps the fill from leaking out through
the nose or mouth), small holes closed. Cross-sectional area per slice along the box's long axis (x here: head to
neck), then a marching-cubes surface whose faces on the box's two x-ends become INLET (top, nasopharynx side) and
OUTLET (bottom); everything else is WALL. Output in millimetres.

Volume layout found in sub001: 160 x 160 x 80 voxels of 1.25 mm; x runs from the top of the head (low x) towards the
neck, y from the face (low y) to the back, z left-right (40 = midline). Seed and box were chosen by looking at the
midline slice of the 'breathe' scan and are reused for every posture of the same person.
Data: Lim et al. 2021, Sci Data, figshare 10.6084/m9.figshare.13725546 (kept outside the repository).
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import scipy.io as sio
from scipy import ndimage as ndi


JOINS: list = []


def join_pieces(mask, radius=1.2):
    """Connect a mask's 3D pieces (in order along x) with thin straight tubes between their closest voxels, so the
    airway is one piece. Each tube is ~2-3 voxels wide, small against the lumen; the count is reported."""
    from scipy.spatial import cKDTree
    lab, n = ndi.label(mask)
    if n <= 1:
        return mask
    pieces = sorted(range(1, n + 1), key=lambda k: np.argwhere(lab == k)[:, 0].mean())
    grid = np.indices(mask.shape).reshape(3, -1).T
    out = mask.copy()
    for a_, b_ in zip(pieces, pieces[1:]):
        pa, pb = np.argwhere(lab == a_), np.argwhere(lab == b_)
        d, k = cKDTree(pb).query(pa)
        p0, p1 = pa[np.argmin(d)], pb[k[np.argmin(d)]]
        JOINS.append({"from_vox": p0.tolist(), "to_vox": p1.tolist(), "gap_vox": float(np.min(d)),
                      "sizes_vox": [int(len(pa)), int(len(pb))]})
        for t in np.linspace(0, 1, int(np.ceil(np.linalg.norm(p1 - p0))) * 2 + 2):
            c = p0 + t * (p1 - p0)
            lo = np.maximum(np.floor(c - radius).astype(int), 0)
            hi = np.minimum(np.ceil(c + radius).astype(int) + 1, mask.shape)
            sub = np.indices(hi - lo).reshape(3, -1).T + lo
            sel = sub[np.linalg.norm(sub - c, axis=1) <= radius]
            out[tuple(sel.T)] = True
    assert ndi.label(out)[1] == 1
    return out


def track_airway(box, start_yz, win, max_vox=10 ** 9):
    """Slice-by-slice airway along x with a half-maximum edge (handles a passage only a few voxels wide, where partial
    volume makes the lumen brighter than any fixed threshold): in each x slice, the darkest point within `win` voxels of
    the previous centre; edge = halfway between that minimum and the median of the tissue ring around it; the region
    below the edge that contains the minimum. Consecutive slices are joined (in-plane dilation by one voxel) so the
    3D mask stays connected. A region above `max_vox` voxels is cut to its dark core; real leaks (into the mouth
    or outside) are caught by the growth guard below. (An earlier fixed cap of 25 voxels, 39 mm2, shrank every normal
    section, since an awake pharynx is typically 50-150 mm2.)"""
    nx = box.shape[0]
    air = np.zeros(box.shape, bool)
    cy, cz = start_yz
    track = []
    for x in range(nx):
        sl = box[x]
        y0, y1 = max(cy - win, 0), min(cy + win + 1, sl.shape[0])
        z0, z1 = max(cz - win, 0), min(cz + win + 1, sl.shape[1])
        crop = sl[y0:y1, z0:z1]
        k = np.unravel_index(np.argmin(crop), crop.shape)
        my, mz = y0 + k[0], z0 + k[1]
        ring = sl[max(my - 6, 0):my + 7, max(mz - 6, 0):mz + 7]
        edge = 0.5 * (sl[my, mz] + np.median(ring))
        lab, _ = ndi.label(sl < edge)
        reg = lab == lab[my, mz]
        if reg.sum() > max_vox:                                 # far larger than any pharynx: keep the core only
            reg &= sl < 0.5 * (sl[my, mz] + edge)
            lab2, _ = ndi.label(reg)
            reg = lab2 == lab2[my, mz]
        prev = air[x - 1].sum() if x > 0 else reg.sum()
        if x > 0 and prev > 0 and reg.sum() > 3 * prev:        # leaked into a neighbouring dark space (mouth, outside)
            yy_, zz_ = np.mgrid[0:sl.shape[0], 0:sl.shape[1]]
            rad = 2.0 * np.sqrt(prev / np.pi) + 1.0
            reg &= (yy_ - cy) ** 2 + (zz_ - cz) ** 2 <= rad ** 2
            if not reg.any():
                reg[my, mz] = True
        air[x] = reg
        cy, cz = int(round(np.mean(np.nonzero(reg)[0]))), int(round(np.mean(np.nonzero(reg)[1])))
        track.append((x, my, mz, float(edge)))
    air = join_pieces(air)
    return air, track


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("volume")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--box", type=int, nargs=6, required=True)
    ap.add_argument("--seed", type=int, nargs=3, help="unused (kept for older calls)")
    ap.add_argument("--thresh", type=float, default=0.12, help="air threshold tried first")
    ap.add_argument("--thresh-max", type=float, default=0.25, help="highest threshold tried for an end-to-end path")
    ap.add_argument("--voxel-mm", type=float, default=1.25)
    ap.add_argument("--method", choices=["threshold", "track"], default="threshold")
    ap.add_argument("--start-yz", type=int, nargs=2, default=[14, 22], help="track: start (y, z) inside the box, voxels")
    ap.add_argument("--window", type=int, default=5, help="track: search radius per slice, voxels")
    ap.add_argument("--smooth-sigma", type=float, default=0.0, help="Gaussian smoothing of the mask (voxels) before the "
                    "surface is built: removes the voxel staircase, which adds contraction losses a real wall does not have")
    ap.add_argument("--max-area-mm2", type=float, default=400.0, help="track: larger slice regions are cut to the core")
    a = ap.parse_args()
    r = np.abs(sio.loadmat(a.volume)["recon"]).astype(np.float32)
    r = ndi.gaussian_filter(r / np.percentile(r, 99), 0.6)
    x0, x1, y0, y1, z0, z1 = a.box
    box = r[x0:x1, y0:y1, z0:z1]

    def through(t):
        """Air below t that connects the box's first and last x-slabs (the airway end to end), or None."""
        lab, _ = ndi.label(box < t)
        ends = set(np.unique(lab[:2])) & set(np.unique(lab[-2:])) - {0}
        return np.isin(lab, list(ends)) if ends else None

    air, t_used = None, None
    if a.method == "track":
        air, track = track_airway(box, a.start_yz, a.window, int(a.max_area_mm2 / a.voxel_mm ** 2))
        t_used = float("nan")
    for t in ([] if a.method == "track" else np.round(np.arange(a.thresh, a.thresh_max + 1e-9, 0.01), 3)):
        air = through(t)
        if air is not None:
            t_used = float(t)
            break
    if air is None:
        json.dump({"volume": a.volume, "connected": False, "thresh_max": a.thresh_max}, open(a.json, "w"), indent=1)
        raise SystemExit(f"{a.volume}: no air path from end to end up to threshold {a.thresh_max} (closed)")
    if a.method == "threshold":
        air = ndi.binary_fill_holes(ndi.binary_closing(air, iterations=1) & (box < t_used * 1.5))
    else:
        air = ndi.binary_fill_holes(air)
    sx = sy = sz = None
    v = a.voxel_mm
    csa = air.sum(axis=(1, 2)) * v * v                          # mm2 per x slice
    # area shared by consecutive slices: the passage the flow actually has between them (a sideways shift of the
    # outline from one slice to the next leaves only the overlap open, however large each slice is)
    overlap = (air[1:] & air[:-1]).sum(axis=(1, 2)) * v * v
    present = np.flatnonzero(csa > 0)
    from skimage import measure
    pad = np.pad(air.astype(np.float32), ((3, 3), (3, 3), (3, 3)))
    if a.smooth_sigma > 0:
        # copy the end slices outwards so smoothing does not round the open ends, smooth, then cut flat caps again
        pad[:3], pad[-3:] = pad[3], pad[-4]
        pad = ndi.gaussian_filter(pad, a.smooth_sigma)
        pad[:3] = 0
        pad[-3:] = 0
        # level that keeps the voxel count (0.5 would shrink a thin lumen: -9 % volume at sigma 0.8, -21 % at 1.2)
        level = float(np.sort(pad.ravel())[::-1][int(air.sum()) - 1])
    else:
        level = 0.5
    verts, faces, _, _ = measure.marching_cubes(pad, level, spacing=(v, v, v))
    verts = verts - 3 * v + np.array([x0, y0, z0]) * v               # back to volume coordinates, mm
    fx = verts[faces][:, :, 0].mean(1)
    lo_x, hi_x = (x0 + present.min()) * v, (x0 + present.max()) * v
    patch = np.where(fx < lo_x + 0.3 * v, "INLET", np.where(fx > hi_x - 0.3 * v, "OUTLET", "WALL"))
    with open(a.out, "w") as f:
        for name in ("WALL", "INLET", "OUTLET"):
            f.write(f"solid {name}\n")
            for tri in faces[patch == name]:
                p = verts[tri]
                n = np.cross(p[1] - p[0], p[2] - p[0])
                n = n / (np.linalg.norm(n) or 1)
                f.write(f"  facet normal {n[0]:e} {n[1]:e} {n[2]:e}\n    outer loop\n" +
                        "".join(f"      vertex {q[0]:.6f} {q[1]:.6f} {q[2]:.6f}\n" for q in p) +
                        "    endloop\n  endfacet\n")
            f.write(f"endsolid {name}\n")
    inner = csa[present.min() + 2: present.max() - 1]
    p0, p1, p2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
    surf_ml = abs(float(np.einsum("ij,ij->i", p0, np.cross(p1, p2)).sum()) / 6000)   # divergence theorem, closed surface
    res = {"smooth_sigma": a.smooth_sigma, "iso_level": level, "surface_volume_ml": surf_ml, "volume": a.volume, "connected": True, "threshold_used": t_used, "voxels": int(air.sum()), "volume_ml": float(air.sum() * v ** 3 / 1000),
           "length_mm": float((present.max() - present.min() + 1) * v),
           "csa_mm2": [float(c) for c in csa], "x_mm": [float((x0 + i) * v) for i in range(len(csa))],
           "min_csa_mm2": float(inner[inner > 0].min()) if np.any(inner > 0) else None,
           "min_csa_at_x_mm": float((x0 + present.min() + 2 + int(np.argmin(np.where(inner > 0, inner, 1e9)))) * v),
           "faces": {k: int((patch == k).sum()) for k in ("WALL", "INLET", "OUTLET")},
           "overlap_mm2": [float(o) for o in overlap],
           "joins": [dict(j, from_x_mm=(x0 + j["from_vox"][0]) * v, to_x_mm=(x0 + j["to_vox"][0]) * v) for j in JOINS]}
    json.dump(res, open(a.json, "w"), indent=1)
    print(f'{a.out}: {a.method} (threshold {t_used:.2f}); airway {res["volume_ml"]:.1f} ml over {res["length_mm"]:.0f} mm, smallest section '
          f'{res["min_csa_mm2"]:.0f} mm2 at x={res["min_csa_at_x_mm"]:.0f} mm; faces {res["faces"]}')


if __name__ == "__main__":
    main()
