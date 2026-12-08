"""GPU lattice-Boltzmann airflow (D3Q19, regularised BGK, sparse fluid-only storage) for comparison with OpenFOAM.

    python lbm_airway.py pipe --dx-mm 0.25 --out pipe.json
    python lbm_airway.py nasalseg IMG.nrrd SEG.nrrd --dx-mm 0.25 --flow-lpm 15 --out P004.json

Same physics and boundary conditions as the OpenFOAM cases (build_case.py): incompressible air (nu 1.5e-5 m2/s,
rho 1.2 kg/m3), steady inhaled flow; inlet = total pressure 0 (anti-bounce-back at static pressure -|u|^2/2), outlet = static
pressure (anti-bounce-back), tuned by a feedback controller until the flow is Q, walls = halfway bounce-back. The method is
transient: it runs until the outlet pressure settles and reports the average over the last window.

Geometry: every lattice node is classed fluid / wall / inlet reservoir / outlet reservoir. For NasalSeg the fluid is the
airway mask (labels 3, 4, 5, largest component) resampled trilinearly at level 0.5, i.e. the same surface marching cubes
gives the OpenFOAM STL; inlet = room air next to the nasal labels; outlet = below the lowest labelled slice (as in
nasalseg_surface.py). Only fluid nodes are stored (indirect addressing), so memory scales with the airway volume.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NU, RHO_AIR = 1.5e-5, 1.2
C = np.array([(0, 0, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1),
              (1, 1, 0), (-1, -1, 0), (1, -1, 0), (-1, 1, 0), (1, 0, 1), (-1, 0, -1), (1, 0, -1), (-1, 0, 1),
              (0, 1, 1), (0, -1, -1), (0, 1, -1), (0, -1, 1)])
W = np.array([1 / 3] + [1 / 18] * 6 + [1 / 36] * 12)
OPP = np.array([0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17])
FLUID, WALL, INLET, OUTLET = 1, 0, 2, 3


# ----------------------------------------------------------------------------------------------------- geometry
def geom_pipe(dx_mm, d_mm=10.0, l_mm=150.0):
    """Straight pipe along z, flow towards -z like the airway: outlet reservoir at z=0, inlet at z=L."""
    r = d_mm / 2 / dx_mm
    n = int(np.ceil(d_mm / dx_mm)) + 4
    nz = int(round(l_mm / dx_mm))
    c0 = (n - 1) / 2
    x, y = np.meshgrid(np.arange(n) - c0, np.arange(n) - c0, indexing="ij")
    disc = (x ** 2 + y ** 2) < r ** 2
    g = np.zeros((n, n, nz + 2), np.int8)
    g[:, :, 1:-1][disc] = FLUID
    g[:, :, 0][disc] = OUTLET
    g[:, :, -1][disc] = INLET
    return g, {"area_lattice_exact": float(np.pi * r ** 2), "disc_cells": int(disc.sum()), "nz": nz}


def geom_nasalseg(img, seg, dx_mm, labels=(3, 4, 5), air_hu=-500.0):
    from scipy import ndimage as ndi
    from nrrd_io import read_nrrd
    v, hdr = read_nrrd(img)
    lab, _ = read_nrrd(seg)
    sp = np.array(hdr["spacing_mm"], float)
    mask = np.isin(lab, labels)
    cc, n = ndi.label(mask)
    sizes = ndi.sum(mask, cc, range(1, n + 1))
    mask = cc == (1 + int(np.argmax(sizes)))
    air = (v < air_hu) & ~np.isin(lab, [1, 2, 3, 4, 5])
    ca, _ = ndi.label(air)
    edge = np.unique(np.concatenate([ca[[0, -1]].ravel(), ca[:, [0, -1]].ravel(), ca[:, :, [0, -1]].ravel()]))
    room = ndi.binary_dilation(np.isin(ca, edge[edge > 0]), iterations=1)
    nasal = ndi.binary_dilation(np.isin(lab, [3, 4]), iterations=2)
    zlo = int(np.nonzero(mask)[2].min())
    idx = np.array(np.nonzero(mask))
    lo, hi = idx.min(1) - 2, idx.max(1) + 2
    # lattice nodes in CT index units
    axes = [np.arange(lo[d] * sp[d], hi[d] * sp[d] + 1e-9, dx_mm) / sp[d] for d in range(3)]
    shape = tuple(len(a) for a in axes)
    g = np.zeros(shape, np.int8)
    mf = np.pad(mask.astype(np.float32), 2)                 # zero border, as the marching-cubes surface has
    for k0 in range(0, shape[2], 16):                       # chunks along z to bound memory
        zz = axes[2][k0:k0 + 16]
        X, Y, Z = np.meshgrid(axes[0], axes[1], zz, indexing="ij")
        pts = np.stack([X.ravel(), Y.ravel(), Z.ravel()])
        fl = ndi.map_coordinates(mf, pts + 2, order=1, mode="constant", cval=0.0) > 0.5
        near = lambda vol: ndi.map_coordinates(vol.astype(np.uint8), pts, order=0, mode="nearest") > 0
        cls = np.full(pts.shape[1], WALL, np.int8)
        cls[near(room) & near(nasal)] = INLET
        cls[pts[2] < zlo - 0.5] = OUTLET                    # below the cut at the lowest labelled slice
        cls[fl] = FLUID
        g[:, :, k0:k0 + 16] = cls.reshape(X.shape)
    # keep the fluid component connected to the outlet (drops isolated specks from resampling)
    fc, nf = ndi.label(g == FLUID)
    if nf > 1:
        sz = ndi.sum(g == FLUID, fc, range(1, nf + 1))
        g[(g == FLUID) & (fc != 1 + int(np.argmax(sz)))] = WALL
    g = np.pad(g, 1)                                         # pad = wall
    return g, {"spacing_ct_mm": sp.tolist(), "airway_ml_ct": float(mask.sum() * np.prod(sp) / 1000),
               "grid": list(g.shape), "zlo": zlo}


# ------------------------------------------------------------------------------------------------------- solver
def build_links(g):
    """Fluid indexing and the pull-stream source of every (direction, fluid node)."""
    shape = np.array(g.shape)
    pos = np.array(np.nonzero(g == FLUID)).T                 # (N, 3)
    N = len(pos)
    lin = np.full(g.size, -1, np.int64)
    lin[np.ravel_multi_index(pos.T, g.shape)] = np.arange(N)
    src = np.empty((19, N), np.int64)
    cls_in = {}
    for k in range(19):
        s = pos - C[k]
        ok = np.all((s >= 0) & (s < shape), 1)
        sc = np.full(N, WALL, np.int8)
        sc[ok] = g[s[ok, 0], s[ok, 1], s[ok, 2]]
        nb = np.full(N, -1, np.int64)
        nb[ok] = lin[np.ravel_multi_index(s[ok].T, g.shape)]
        src[k] = np.where(nb >= 0, k * N + nb, OPP[k] * N + np.arange(N))   # default: bounce-back
        cls_in[k] = sc
    inl = [(k, np.nonzero(cls_in[k] == INLET)[0]) for k in range(1, 19)]
    out = [(k, np.nonzero(cls_in[k] == OUTLET)[0]) for k in range(1, 19)]
    return pos, src, inl, out


def run(g, dx_mm, q_m3s, u_in_lb=0.01, a_in_mm2=None, dp_guess_pa=5.0, cs_smag=0.0, max_steps=400000, check=1000, settle=0.002, log=print,
        dev="cuda"):
    import torch
    t0 = time.time()
    pos, src, inl, out = build_links(g)
    N = len(pos)
    dx = dx_mm / 1000
    # time step from a target lattice speed at the inlet (mean); viscosity in lattice units sets tau
    u_in = q_m3s / (a_in_mm2 * 1e-6)
    dt = u_in_lb * dx / u_in
    nu_lb = NU * dt / dx ** 2
    tau = 3 * nu_lb + 0.5
    cu = dx / dt                                             # lattice -> m/s
    p_scale = RHO_AIR * cu ** 2 / 3                          # (rho_lb - 1) -> Pa
    in_nodes = np.unique(np.concatenate([i for _, i in inl]))
    # outlet nodes = fluid nodes with the outlet reservoir straight below (direction 5 pulls from -z)
    out_nodes = dict(out)[5]
    a_out_lb = float(len(out_nodes))
    u_out_lb = q_m3s / (a_out_lb * dx ** 2) / cu
    f32 = torch.float32
    Ct = torch.tensor(C, dtype=f32, device=dev)
    Wt = torch.tensor(W, dtype=f32, device=dev)[:, None]
    srcT = torch.from_numpy(src.ravel()).to(dev)
    del src
    CC = torch.einsum("ka,kb->kab", Ct, Ct)
    Q = CC - torch.eye(3, device=dev) / 3                                      # c c - cs2 I
    outn = torch.from_numpy(out_nodes).to(dev)
    inn = torch.from_numpy(in_nodes).to(dev)
    g_ = torch.zeros((19, N), dtype=f32, device=dev)         # g = f - w (deviation form, better float32 accuracy)

    def feq_dev(rho, u):
        cu_ = Ct @ u                                         # (19, N)
        uu = (u * u).sum(0)
        return Wt * (rho - 1) + Wt * rho * (3 * cu_ + 4.5 * cu_ ** 2 - 1.5 * uu)

    # boundary links as flat index arrays (one vectorised update each)
    o_k = np.concatenate([np.full(len(i), k) for k, i in out]); o_n = np.concatenate([i for _, i in out])
    i_k = np.concatenate([np.full(len(i), k) for k, i in inl]); i_n = np.concatenate([i for _, i in inl])
    tt = lambda x, dt_=torch.int64: torch.as_tensor(x, dtype=dt_, device=dev)
    # outlet profile: fully developed laminar shape on the cut (Poisson, zero at the wall), mean 1 over the cut
    prof = np.zeros(N)
    op = pos[out_nodes]
    m2 = np.zeros(tuple(op[:, :2].max(0) + 2), bool); m2[op[:, 0], op[:, 1]] = True
    phi = np.zeros(m2.shape)
    for _ in range(4000):
        nb = np.zeros_like(phi)
        nb[1:] += phi[:-1]; nb[:-1] += phi[1:]; nb[:, 1:] += phi[:, :-1]; nb[:, :-1] += phi[:, 1:]
        phi = np.where(m2, (nb + 1) / 4, 0)
    prof[out_nodes] = phi[op[:, 0], op[:, 1]] / phi[op[:, 0], op[:, 1]].mean()
    # the profile used at the cut is the flow one layer up (as OpenFOAM's flowRateOutletVelocity), scaled to Q;
    # the Poisson shape only seeds it while the flow starts
    above = np.array([j for j in out_nodes])
    up_pos = pos[out_nodes] + [0, 0, 1]
    key = np.ravel_multi_index(pos.T, g.shape)
    order = np.argsort(key)
    hit = np.searchsorted(key[order], np.ravel_multi_index(up_pos.T, g.shape))
    hit = np.clip(hit, 0, N - 1)
    ok = key[order][hit] == np.ravel_multi_index(up_pos.T, g.shape)
    above[ok] = order[hit[ok]]
    o_flat, o_node, o_c, o_w = tt(o_k * N + o_n), tt(o_n), tt(C[o_k], f32), tt(W[o_k], f32)
    i_flat, i_node, i_c, i_w = tt(i_k * N + i_n), tt(i_n), tt(C[i_k], f32), tt(W[i_k], f32)
    om = 1 - 1 / tau

    def abb(gf, flat, node, c_, w_, r0, u, total):
        """anti-bounce-back pressure condition, u from the node. total=True: r0 is the total pressure (inflow from
        a reservoir, static = r0 - 1.5|u|^2); False: r0 is the static pressure (outflow)."""
        ui = u[:, node]
        uu = (ui * ui).sum(0)
        cu_ = (c_ * ui.T).sum(1)
        # total pressure only where the flow enters (c_k points into the fluid); leaving flow sees static r0
        r = r0 - 1.5 * uu * (cu_ > 0) if total else r0 + 0 * uu
        return gf.index_put((flat,), -gf[flat] + 2 * w_ * (r * (1 + 4.5 * cu_ ** 2 - 1.5 * uu) - 1))

    def step_fn(g_, r_out):
        # collision (regularised BGK: non-equilibrium projected on its second moment)
        rho = 1 + g_.sum(0)
        u = (Ct.T @ g_) / rho
        geq = feq_dev(rho, u)
        Pi = torch.einsum("kab,kn->abn", CC, g_ - geq)
        if cs_smag > 0:                                      # Smagorinsky: local relaxation time from |Pi_neq|
            pn = torch.sqrt((Pi * Pi).sum((0, 1)))
            te = 0.5 * (tau + torch.sqrt(tau ** 2 + 18 * 2 ** 0.5 * cs_smag ** 2 * pn / rho))
            omv = 1 - 1 / te
        else:
            te, omv = None, om
        post = geq + omv * (Wt * 4.5 * torch.einsum("kab,abn->kn", Q, Pi))
        # streaming (pull), bounce-back folded into the source index
        gf = post.reshape(-1)[srcT]
        # boundary links hold the bounced-back post-collision value g*_opp
        gf = abb(gf, i_flat, i_node, i_c, i_w, 1.0, u, True)         # nostrils: total pressure 0
        gf = abb(gf, o_flat, o_node, o_c, o_w, r_out, u, False)      # throat: static pressure, tuned to give Q
        return gf.view(19, N), rho, u, (te if te is not None else rho * 0 + tau)

    try:
        step_c = torch.compile(step_fn, dynamic=False)
        step_c(g_.clone(), torch.tensor(0.0, device=dev))
        compiled = True
    except Exception as e:                                   # fall back to eager PyTorch
        log(f"torch.compile unavailable ({type(e).__name__}); eager mode"); step_c, compiled = step_fn, False
    hist, step = [], 0
    drop0 = dp_guess_pa / p_scale                           # starting guess only; the controller sets the value
    drop = 0.0
    rho = torch.ones(N, device=dev); u = torch.zeros((3, N), device=dev)
    log(f"N={N} fluid nodes, grid {list(g.shape)}, dt={dt:.3e} s, tau={tau:.5f}, u_out_lb={u_out_lb:.4f}, "
        f"inlet links {len(i_n)}, outlet nodes {len(out_nodes)}, compiled {compiled}, setup {time.time() - t0:.1f} s")
    set_in, set_out = set(i_n.tolist()), set(o_n.tolist())
    t1 = time.time()
    r_t = torch.ones((), device=dev)
    while step < max_steps:
        ramp = min(1.0, step / 20000)                        # start the flow gently
        if ramp < 1:
            drop = drop0 * ramp
        r_t.fill_(1 - drop)
        g_, rho, u, te_ = step_c(g_, r_t)
        step += 1
        if step % check == 0:
            if not torch.isfinite(g_[:, :1000]).all():
                log(f"step {step}: NaN, unstable"); return {"stable": False, "steps": step, "tau": tau, "dt_s": dt}, None
            ro, uo = rho[outn], u[:, outn]
            q_lb = float((ro * uo[2]).sum()) * -1               # mass flux out through the bottom nodes
            q_now = q_lb * dx ** 2 * cu
            if ramp >= 1:                                       # flow controller (dp ~ Q^1.7), damped
                drop *= float(np.clip((q_m3s / max(q_now, 1e-12)) ** 0.6, 0.97, 1.03))
            p_out = float((ro - 1).mean()) * p_scale
            p_in = float((rho[inn] - 1).mean()) * p_scale
            umax = float(u.norm(dim=0).max())
            hist.append((step, -p_out, p_in - p_out, q_now, umax))
            if os.environ.get("LBM_DEBUG"):
                un = u.norm(dim=0); im = int(un.argmax()); p_ = pos[im]
                kind = "inlet" if im in set_in else "outlet" if im in set_out else "interior"
                log(f"  step {step}: umax {float(un[im]):.3f} at {p_.tolist()} ({kind}), rho range "
                    f"{float(rho.min()):.4f}..{float(rho.max()):.4f}")
            if step % (check * 10) == 0:
                log(f"step {step}: dp {-p_out:.4f} Pa, Q {q_now * 6e4:.3f} L/min, umax_lb {umax:.3f}, "
                    f"{(time.time() - t1) / step * 1e3:.2f} ms/step")
            # settled: last window of 20 checks differs from the one before by < settle (relative)
            if ramp >= 1 and len(hist) >= 40:
                a1 = np.mean([h[1] for h in hist[-20:]]); a0 = np.mean([h[1] for h in hist[-40:-20]])
                if abs(a1 - a0) / abs(a1) < settle and abs(hist[-1][3] / q_m3s - 1) < 0.005:
                    break
    torch.cuda.synchronize()
    tw = time.time() - t1
    last = hist[-20:]
    res = {"stable": True, "fluid_nodes": N, "steps": step, "dt_s": dt, "tau": tau, "dx_mm": dx_mm,
           "dp_pa_from_atmosphere": float(np.mean([h[1] for h in last])),
           "dp_static_pa": float(np.mean([h[2] for h in last])),
           "dp_swing_last_window_pct": float(100 * np.ptp([h[1] for h in last]) / abs(np.mean([h[1] for h in last]))),
           "q_lpm": float(np.mean([h[3] for h in last]) * 6e4), "umax_lattice": float(max(h[4] for h in last)),
           "umax_m_s": float(max(h[4] for h in last) * cu), "solve_s": tw, "setup_s": t1 - t0,
           "ms_per_step": tw / step * 1e3, "mlups": N * step / tw / 1e6,
           "gpu_peak_gb": torch.cuda.max_memory_allocated() / 1e9, "smagorinsky_cs": cs_smag,
           # eddy viscosity relative to the molecular one, over the fluid and where it is largest
           "nu_t_over_nu_mean": float(((te_ - tau) / (tau - 0.5)).mean()),
           "nu_t_over_nu_p99": float(torch.quantile(((te_ - tau) / (tau - 0.5))[::17], 0.99)),
           "nu_t_over_nu_max": float(((te_ - tau) / (tau - 0.5)).max()), "history": hist}
    return res, (rho, u, pos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["pipe", "nasalseg"])
    ap.add_argument("img", nargs="?")
    ap.add_argument("seg", nargs="?")
    ap.add_argument("--dx-mm", type=float, default=0.25)
    ap.add_argument("--flow-lpm", type=float, default=15.0)
    ap.add_argument("--u-in-lb", type=float, default=0.01, help="lattice speed of the mean inlet flow (sets dt)")
    ap.add_argument("--inlet-area-mm2", type=float, help="nostril area for the time step (default: from the lattice)")
    ap.add_argument("--dp-guess-pa", type=float, default=5.0, help="starting outlet suction; the controller tunes it")
    ap.add_argument("--smagorinsky", type=float, default=0.0, help="Smagorinsky constant (0 = laminar, as OpenFOAM)")
    ap.add_argument("--max-steps", type=int, default=400000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.kind == "pipe":
        g, info = geom_pipe(a.dx_mm)
        area = info["disc_cells"] * a.dx_mm ** 2
        res, st = run(g, a.dx_mm, a.flow_lpm / 6e4, a.u_in_lb, area, a.dp_guess_pa, a.smagorinsky, a.max_steps)
        if st is None:
            json.dump(res, open(a.out, "w"), indent=1); print(res); return
        rho, u, pos = st
        # developed-flow check: pressure gradient over the middle third vs Hagen-Poiseuille (exact)
        import torch
        p = ((rho - 1).cpu().numpy()) * RHO_AIR * (a.dx_mm / 1000 / res["dt_s"]) ** 2 / 3
        z = pos[:, 2]; nz = info["nz"]
        zs = np.arange(nz // 3, 2 * nz // 3)
        pm = np.array([p[z == k].mean() for k in zs])
        grad = np.polyfit(zs * a.dx_mm / 1000, pm, 1)[0]
        d = 10e-3; um = a.flow_lpm / 6e4 / (np.pi * d ** 2 / 4)
        res.update(info, grad_pa_per_m=float(grad), grad_poiseuille_pa_per_m=float(32 * NU * RHO_AIR * um / d ** 2),
                   grad_error_pct=float(100 * (grad / (32 * NU * RHO_AIR * um / d ** 2) - 1)),
                   reynolds=float(um * d / NU))
    else:
        g, info = geom_nasalseg(a.img, a.seg, a.dx_mm)
        n_in = int((g == INLET).sum())
        area = a.inlet_area_mm2 or 304.0
        res, _ = run(g, a.dx_mm, a.flow_lpm / 6e4, a.u_in_lb, area, a.dp_guess_pa, a.smagorinsky, a.max_steps)
        res.update(info, fluid_ml=float(N_ := (res.get("fluid_nodes") or 0)) * a.dx_mm ** 3 / 1000)
    hist = res.pop("history", None)
    json.dump(res, open(a.out, "w"), indent=1)
    if hist:
        np.savetxt(a.out.replace(".json", "_history.txt"), np.array(hist),
                   header="step dp_from_atm_pa dp_static_pa q_m3s umax_lattice")
    print(json.dumps({k: v for k, v in res.items() if not isinstance(v, list)}))


if __name__ == "__main__":
    main()
