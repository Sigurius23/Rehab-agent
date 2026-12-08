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
    a = ap.parse_args()
    import gmsh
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
    mdot = RHO * a.flow_lpm / 6e4
    # nostrils: uniform normal velocity giving Q; throat: static pressure 0. The comparable figure to OpenFOAM's
    # (total pressure 0 at the nostrils) is the drop from the nostrils' mean total pressure to the throat's static.
    t = solids["INLET"]
    a_in = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() * 1e-6
    u_in = a.flow_lpm / 6e4 / a_in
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
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CONV_NUM_METHOD_FLOW= FDS
MUSCL_FLOW= YES
SLOPE_LIMITER_FLOW= NONE
TIME_DISCRE_FLOW= EULER_IMPLICIT
CFL_NUMBER= {a.cfl}
CFL_ADAPT= NO
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 20
ITER= {a.iterations}
CONV_FIELD= RMS_PRESSURE
CONV_RESIDUAL_MINVAL= -20
CONV_STARTITER= 10
MESH_FILENAME= mesh.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= (INNER_ITER, WALL_TIME, RMS_PRESSURE, RMS_VELOCITY-X, SURFACE_STATIC_PRESSURE, SURFACE_PRESSURE_DROP, SURFACE_MASSFLOW)
HISTORY_OUTPUT= (ITER, RMS_RES, FLOW_COEFF, FLOW_COEFF_SURF)
CONV_FILENAME= history
OUTPUT_FILES= (RESTART)
OUTPUT_WRT_FREQ= 1000
SCREEN_WRT_FREQ_INNER= 50
"""
    open(os.path.join(a.case, "config.cfg"), "w").write(cfg)
    info = dict(stl=os.path.abspath(a.stl), flow_lpm=a.flow_lpm, mass_flow_kg_s=mdot, inlet_area_m2=a_in, u_in_m_s=u_in, subdivide=a.subdivide,
                h_mm=a.h_mm, tetrahedra=int(ntet), nodes=int(nnode), mesh_s=time.time() - t0)
    json.dump(info, open(os.path.join(a.case, "case.json"), "w"), indent=1)
    print(json.dumps(info))


if __name__ == "__main__":
    main()
