"""SU2 comparison case from the same STL as the OpenFOAM runs (independent finite-volume code, tetrahedral mesh).

    python su2_case.py --stl P004.stl --case DIR --flow-lpm 15 [--subdivide 1] [--h-mm 0.35]

Surface: the STL triangles, each split into 4 per --subdivide level (the shape is unchanged; edges get shorter).
Volume: gmsh tetrahedra up to --h-mm. Markers INLET, OUTLET, WALL from the STL solids. Physics as build_case.py:
incompressible laminar air (rho 1.2 kg/m3, mu 1.8e-5 Pa s), nostrils at a uniform velocity giving Q, throat at static
pressure 0, no-slip walls (SU2's pressure-inlet/mass-flow-outlet pair diverged on this case). Reported drop: nostrils'
mean total pressure minus the throat's static pressure, comparable to OpenFOAM's (total pressure 0 at the nostrils). Run with SU2_CFD (or mpirun -np N SU2_CFD) in DIR.
Needs the su2 conda env (~/rehab-agent-data/airway/envs/su2: su2 8.5.0, gmsh, python-gmsh).
"""
from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np

RHO, MU = 1.2, 1.8e-5


def read_stl(path):
    solids, cur, name = {}, [], None
    for line in open(path):
        t = line.split()
        if not t:
            continue
        if t[0] == "solid":
            name, cur = t[1], []
        elif t[0] == "vertex":
            cur.append([float(x) for x in t[1:4]])
        elif t[0] == "endsolid":
            solids[name] = np.array(cur).reshape(-1, 3, 3)
    return solids


def subdivide(tri):
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
    return np.concatenate([np.stack(x, 1) for x in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stl", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--flow-lpm", type=float, default=15.0)
    ap.add_argument("--subdivide", type=int, default=1)
    ap.add_argument("--h-mm", type=float, default=0.35)
    ap.add_argument("--iterations", type=int, default=3000)
    ap.add_argument("--cfl", type=float, default=5.0)
    ap.add_argument("--outlet-damping", type=float, default=0.02, help="mass-flow outlet pressure update factor")
    ap.add_argument("--threads", type=int, default=8, help="gmsh meshing threads")
    ap.add_argument("--muscl", choices=["YES", "NO"], default="NO", help="second-order reconstruction (start with NO)")
    ap.add_argument("--limiter", default="NONE", help="SLOPE_LIMITER_FLOW, e.g. NONE, VENKATAKRISHNAN")
    ap.add_argument("--grad", default="GREEN_GAUSS", help="NUM_METHOD_GRAD")
    ap.add_argument("--cfl-max", type=float, default=100.0, help="adaptive CFL ceiling")
    ap.add_argument("--u-scale", type=float, default=1.0, help="inlet velocity factor (rim nodes are wall nodes)")
    ap.add_argument("--config-only", action="store_true", help="rewrite config.cfg, keep the mesh")
    a = ap.parse_args()
    os.makedirs(a.case, exist_ok=True)
    t0 = time.time()
    solids = read_stl(a.stl)
    for _ in range(a.subdivide):
        solids = {k: subdivide(v) for k, v in solids.items()}
    # one STL with the refined solids, merged by gmsh as one discrete surface per solid
    fine = os.path.join(a.case, "surface_refined.stl")
    with open(fine, "w") as f:
        for name in ("WALL", "INLET", "OUTLET"):
            f.write(f"solid {name}\n")
            for t in solids[name]:
                f.write("facet normal 0 0 0\nouter loop\n" + "".join(f"vertex {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n"
                                                                     for p in t) + "endloop\nendfacet\n")
            f.write(f"endsolid {name}\n")
    if a.config_only:
        write_config(a, json.load(open(os.path.join(a.case, "case.json"))))
        return
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 1)
    gmsh.option.setNumber("General.NumThreads", a.threads)
    gmsh.merge(fine)
    surfs = gmsh.model.getEntities(2)
    names = {t: gmsh.model.getEntityName(2, t) for _, t in surfs}
    loop = gmsh.model.geo.addSurfaceLoop([t for _, t in surfs])
    vol = gmsh.model.geo.addVolume([loop])
    gmsh.model.geo.synchronize()
    for t, n in names.items():
        gmsh.model.addPhysicalGroup(2, [t], name=n)
    gmsh.model.addPhysicalGroup(3, [vol], name="AIR")
    gmsh.option.setNumber("Mesh.MeshSizeMax", a.h_mm)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)          # HXT, parallel
    gmsh.option.setNumber("Mesh.Optimize", 1)
    gmsh.model.mesh.generate(3)
    gmsh.option.setNumber("Mesh.ScalingFactor", 0.001)     # mm -> m
    gmsh.write(os.path.join(a.case, "mesh.su2"))
    ntet = sum(len(e) for e in gmsh.model.mesh.getElements(3)[1])
    nnode = len(gmsh.model.mesh.getNodes()[0])
    gmsh.finalize()
    t = solids["INLET"]
    a_in = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() * 1e-6
    info = dict(stl=os.path.abspath(a.stl), flow_lpm=a.flow_lpm, inlet_area_m2=a_in, subdivide=a.subdivide,
                h_mm=a.h_mm, tetrahedra=int(ntet), nodes=int(nnode), mesh_s=time.time() - t0)
    json.dump(info, open(os.path.join(a.case, "case.json"), "w"), indent=1)
    write_config(a, info)
    print(json.dumps(info))


def write_config(a, info):
    # nostrils: uniform normal velocity giving Q (times --u-scale, since rim nodes count as wall); throat: static
    # pressure 0. Comparable to OpenFOAM's figure (total pressure 0 at the nostrils): nostrils' mean total pressure
    # minus the throat's static pressure.
    u_in = a.flow_lpm / 6e4 / info["inlet_area_m2"] * a.u_scale
    restart = "YES" if os.path.exists(os.path.join(a.case, "restart.dat")) else "NO"
    cfg = f"""% SU2 incompressible laminar, written by su2_case.py
SOLVER= INC_NAVIER_STOKES
KIND_TURB_MODEL= NONE
INC_NONDIM= DIMENSIONAL
INC_DENSITY_MODEL= CONSTANT
INC_DENSITY_INIT= {RHO}
INC_VELOCITY_INIT= (0.0, 0.0, 0.0)
INC_ENERGY_EQUATION= NO
VISCOSITY_MODEL= CONSTANT_VISCOSITY
MU_CONSTANT= {MU}
MARKER_HEATFLUX= (WALL, 0.0)
INC_INLET_TYPE= VELOCITY_INLET
INLET_USE_NORMAL= YES
MARKER_INLET= (INLET, 288.15, {u_in:.6f}, 1.0, 0.0, 0.0)
INC_OUTLET_TYPE= PRESSURE_OUTLET
MARKER_OUTLET= (OUTLET, 0.0)
MARKER_ANALYZE= (INLET, OUTLET)
MARKER_ANALYZE_AVERAGE= AREA
MARKER_MONITORING= (WALL)
NUM_METHOD_GRAD= {a.grad}
CONV_NUM_METHOD_FLOW= FDS
MUSCL_FLOW= {a.muscl}
SLOPE_LIMITER_FLOW= {a.limiter}
TIME_DISCRE_FLOW= EULER_IMPLICIT
CFL_NUMBER= {a.cfl}
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.8, 1.1, 1.0, {a.cfl_max} )
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-4
LINEAR_SOLVER_ITER= 30
ITER= {a.iterations}
CONV_FIELD= RMS_PRESSURE
CONV_RESIDUAL_MINVAL= -20
CONV_STARTITER= 10
MESH_FILENAME= mesh.su2
MESH_FORMAT= SU2
RESTART_SOL= {restart}
SOLUTION_FILENAME= restart.dat
RESTART_FILENAME= restart.dat
SCREEN_OUTPUT= (INNER_ITER, WALL_TIME, RMS_PRESSURE, RMS_VELOCITY-X, SURFACE_STATIC_PRESSURE, SURFACE_PRESSURE_DROP, SURFACE_MASSFLOW)
HISTORY_OUTPUT= (ITER, RMS_RES, FLOW_COEFF, FLOW_COEFF_SURF)
CONV_FILENAME= history
OUTPUT_FILES= (RESTART)
OUTPUT_WRT_FREQ= 250
SCREEN_WRT_FREQ_INNER= 50
"""
    open(os.path.join(a.case, "config.cfg"), "w").write(cfg)


def summarise(case):
    """pressure drop and mass flows from history.csv (last row) plus settling over the last 10 % of iterations"""
    import csv
    r = [{k.strip().strip('"'): v for k, v in x.items()} for x in csv.DictReader(open(os.path.join(case, "history.csv")))]
    dp = [float(x["Avg_TotalPress(INLET)"]) - float(x["Avg_Press(OUTLET)"]) for x in r]
    k = max(len(dp) // 10, 1)
    last = r[-1]
    return {"iterations": len(r), "dp_pa": dp[-1], "dp_drift_last10pct": abs(dp[-1] - dp[-k - 1]) / abs(dp[-1]),
            "mdot_in": float(last["Avg_Massflow(INLET)"]), "mdot_out": -float(last["Avg_Massflow(OUTLET)"]),
            "rms_p": float(last["rms[P]"])}


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "summary":
        print(json.dumps(summarise(sys.argv[2])))
    else:
        main()
