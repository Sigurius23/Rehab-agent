"""Nostril-to-throat airway surface from one NasalSeg case (CT 0.59 x 0.59 x 1.5 mm with manual labels), as a closed
STL with INLET (nostrils), OUTLET (throat, where the scan ends) and WALL patches, in millimetres.

    python nasalseg_surface.py IMG.nrrd SEG.nrrd --out airway.stl --json airway.json [--smooth-sigma 0.7]

Airway = labels 3, 4 (right and left nasal cavity) and 5 (pharynx; in these scans it runs from the back of the nose
behind the soft palate to the lower edge of the scan); the maxillary sinuses (1, 2) are left out. Faces are classed
by what lies just outside them: room air (below -500 HU and connected to the volume border once the labelled spaces
are removed) next to a nasal-cavity label -> INLET; the cut at the lowest labelled slice -> OUTLET; anything else
(tissue, sinus openings, unlabelled air cells) -> WALL. Faces where the pharynx touches room air (an open mouth) are
counted and kept as wall: the runs model nose breathing.
Data: Zhang et al. 2024, Sci Data, NasalSeg, Zenodo 10.5281/zenodo.12177181 (kept outside the repository).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nrrd_io import read_nrrd  # noqa: E402

PAD = 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("img")
    ap.add_argument("seg")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--labels", type=int, nargs="+", default=[3, 4, 5])
    ap.add_argument("--air-hu", type=float, default=-500.0, help="room-air threshold (half way between air and tissue)")
    ap.add_argument("--smooth-sigma", type=float, default=0.0,
                    help="Gaussian smoothing of the mask in voxels, volume-preserving iso level (see seg_pharynx.py)")
    a = ap.parse_args()
    from skimage import measure
    v, hdr = read_nrrd(a.img)
    lab, _ = read_nrrd(a.seg)
    sp = np.array(hdr["spacing_mm"])
    mask = np.isin(lab, a.labels)
    cc, n = ndi.label(mask)
    sizes = ndi.sum(mask, cc, range(1, n + 1))
    mask = cc == (1 + int(np.argmax(sizes)))
    dropped = int(sizes.sum() - sizes.max())
    # room air: below threshold, not a labelled space, connected to the volume border
    air = (v < a.air_hu) & ~np.isin(lab, [1, 2, 3, 4, 5])
    ca, _ = ndi.label(air)
    edge = np.unique(np.concatenate([ca[[0, -1]].ravel(), ca[:, [0, -1]].ravel(), ca[:, :, [0, -1]].ravel()]))
    room = np.isin(ca, edge[edge > 0])
    zlo = int(np.nonzero(mask)[2].min())
    dist = ndi.distance_transform_edt(mask, sampling=sp)
    deep = np.unravel_index(int(np.argmax(dist)), mask.shape)   # deepest airway voxel: a safe inside point
    # surface; the outlet end is copied outward before smoothing so the cut stays flat
    pad = np.pad(mask.astype(np.float32), PAD)
    if a.smooth_sigma > 0:
        lo = PAD + zlo
        pad[:, :, :lo] = pad[:, :, lo:lo + 1]
        pad = ndi.gaussian_filter(pad, a.smooth_sigma)
        pad[:, :, :lo] = 0
        level = float(np.sort(pad.ravel())[::-1][int(mask.sum()) - 1])
    else:
        level = 0.5
    verts, faces, normals, _ = measure.marching_cubes(pad, level)          # voxel index units (padded)
    vi = verts - PAD
    c = vi[faces].mean(1)
    nrm = normals[faces].mean(1)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)

    def at(vol, p):
        q = np.clip(np.round(p).astype(int), 0, np.array(vol.shape) - 1)
        return vol[q[:, 0], q[:, 1], q[:, 2]]
    # outward = the side of the face that is not airway
    out_sign = np.where(at(mask, c + nrm).astype(int) <= at(mask, c - nrm).astype(int), 1.0, -1.0)
    nout = nrm * out_sign[:, None]
    room_d = ndi.binary_dilation(room, iterations=1)
    outside_room = at(room_d, c + 1.5 * nout)
    inside_lab = at(lab, c - 1.0 * nout)
    near_nasal = np.isin(inside_lab, [3, 4]) | np.isin(at(lab, c - 2.0 * nout), [3, 4])
    patch = np.full(len(faces), "WALL", dtype=object)
    patch[outside_room & near_nasal] = "INLET"
    patch[c[:, 2] < zlo - 0.25] = "OUTLET"
    mouth = int((outside_room & ~near_nasal & (patch == "WALL")).sum())
    # physical coordinates (LPS, mm) for the STL
    org = np.array(hdr["origin_mm"])
    vmm = vi * sp + org
    with open(a.out, "w") as f:
        for name in ("WALL", "INLET", "OUTLET"):
            f.write(f"solid {name}\n")
            for tri in faces[patch == name]:
                p = vmm[tri]
                nn = np.cross(p[1] - p[0], p[2] - p[0])
                nn = nn / (np.linalg.norm(nn) or 1)
                f.write(f"  facet normal {nn[0]:e} {nn[1]:e} {nn[2]:e}\n    outer loop\n" +
                        "".join(f"      vertex {q[0]:.6f} {q[1]:.6f} {q[2]:.6f}\n" for q in p) + "    endloop\n  endfacet\n")
            f.write(f"endsolid {name}\n")
    p0, p1, p2 = vmm[faces[:, 0]], vmm[faces[:, 1]], vmm[faces[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1)
    vox_ml = float(np.prod(sp)) / 1000
    res = {"img": os.path.basename(a.img), "spacing_mm": sp.tolist(), "labels": a.labels,
           "volume_ml": {str(k): float((lab == k).sum() * vox_ml) for k in (1, 2, 3, 4, 5)},
           "airway_ml": float(mask.sum() * vox_ml), "dropped_voxels_not_connected": dropped,
           "surface_volume_ml": abs(float(np.einsum("ij,ij->i", p0, np.cross(p1, p2)).sum()) / 6000),
           "smooth_sigma": a.smooth_sigma, "iso_level": level,
           "faces": {k: int((patch == k).sum()) for k in ("WALL", "INLET", "OUTLET")},
           "area_mm2": {k: float(area[patch == k].sum()) for k in ("INLET", "OUTLET")},
           "pharynx_faces_touching_room_air": mouth,
           "lowest_slice_z_mm": float(org[2] + zlo * sp[2]),
           "inside_point_mm": (np.array(deep) * sp + org).tolist(), "inside_depth_mm": float(dist[deep])}
    json.dump(res, open(a.json, "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("airway_ml", "faces", "area_mm2", "pharynx_faces_touching_room_air",
                                          "dropped_voxels_not_connected")}))


if __name__ == "__main__":
    main()
