"""Airway CFD case from a closed airway surface (STL with patches for wall, inlet and outlet), for OpenFOAM v2412.

    python build_case.py --stl CarletonStdNasalModel.stl --case cases/carleton_10lpm --flow-lpm 10 \
        --inlet FINAL_NOSTRIL --outlet OUTLET --wall WALL --scale 0.001 --cell-mm 1.0 --level 2

Steady laminar inhalation (simpleFoam, incompressible air, nu 1.5e-5 m^2/s): the outlet (nasopharynx) draws a fixed
volumetric flow, the inlet (nostril) is at atmospheric total pressure, walls are no-slip. Records the area-averaged
static pressure on inlet and outlet patches (kinematic, x rho 1.2 kg/m^3 = Pa) for the pressure drop and resistance.
Background mesh `--cell-mm`, refined `--level` times at the surface (cell size cell/2^level). Laminar is the usual
choice at rest (about 7.5-15 L/min per side); exercise flows need a turbulence or scale-resolving model.
Patch names default to the Carleton standardised nasal model (Liu et al. 2009, CC-BY 4.0).
"""
from __future__ import annotations

import argparse
import os
import re

import numpy as np

HEADER = """FoamFile
{{
    version 2.0;
    format ascii;
    class {cls};
    object {obj};
}}
"""


def read_ascii_stl(path):
    solids, cur = {}, None
    for line in open(path):
        t = line.split()
        if not t:
            continue
        if t[0] == "solid":
            cur = " ".join(t[1:]) or "solid"
            solids[cur] = []
        elif t[0] == "vertex":
            solids[cur].append([float(x) for x in t[1:4]])
    return {k: np.array(v) for k, v in solids.items()}


def write_scaled_stl(src, dst, scale):
    with open(src) as f, open(dst, "w") as g:
        for line in f:
            s = line.lstrip()
            if s.startswith("vertex"):
                x = [float(v) * scale for v in s.split()[1:4]]
                g.write(f"      vertex {x[0]:.9e} {x[1]:.9e} {x[2]:.9e}\n")
            else:
                g.write(line)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(text)


DEFAULT = """SIMPLE { nNonOrthogonalCorrectors 1; consistent yes; residualControl { p 1e-5; U 1e-6; } }
relaxationFactors { equations { U 0.7; } fields { p 0.3; } }
"""
ROBUST = """SIMPLE { nNonOrthogonalCorrectors 2; consistent no; residualControl { p 1e-5; U 1e-6; } }
relaxationFactors { equations { U 0.5; } fields { p 0.2; } }
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stl", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--flow-lpm", type=float, required=True, help="inhaled flow through this airway, L/min")
    ap.add_argument("--inlet", default="FINAL_NOSTRIL")
    ap.add_argument("--outlet", default="OUTLET")
    ap.add_argument("--wall", default="WALL")
    ap.add_argument("--scale", type=float, default=0.001, help="STL units to metres")
    ap.add_argument("--cell-mm", type=float, default=1.0)
    ap.add_argument("--level", type=int, default=2)
    ap.add_argument("--iterations", type=int, default=3000)
    ap.add_argument("--settle-tol", type=float, default=0.0, help="stop when the outlet pressure's running average "
                    "changes less than this (relative) over the window; 0 = run to the residual criteria or endTime")
    ap.add_argument("--settle-window", type=int, default=100)
    ap.add_argument("--inside-mm", type=float, nargs=3, help="point inside the airway, STL units")
    ap.add_argument("--robust", action="store_true", help="plain SIMPLE, lower relaxation, more non-orthogonal "
                    "correction: for jets behind narrow throats where SIMPLEC drifts into a non-conserving state")
    ap.add_argument("--extra-wall", action="append", default=[], help="further no-slip STL region (repeatable)")
    ap.add_argument("--region-level", action="append", default=[], metavar="NAME=L",
                    help="surface refinement level for one region, overriding --level (repeatable)")
    ap.add_argument("--probe-mm", action="append", default=[], nargs=3, type=float, metavar=("X", "Y", "Z"),
                    help="point (STL units) where p is recorded every 50 iterations (repeatable)")
    ap.add_argument("--layers", type=int, default=0, help="prism layers on --wall (snappy addLayers; 0 = none)")
    ap.add_argument("--accurate-schemes", action="store_true", help="unlimited gradients and full non-orthogonal "
                    "correction (Gauss linear / corrected) instead of the limited defaults")
    ap.add_argument("--sst", action="store_true", help="steady k-omega SST RANS instead of laminar (low inflow "
                    "turbulence, wall-resolved: nutLowReWallFunction)")
    a = ap.parse_args()
    walls = [a.wall] + a.extra_wall
    levels = {r: a.level for r in walls + [a.inlet, a.outlet]}
    for kv in a.region_level:
        k, v = kv.split("=")
        levels[k] = int(v)

    solids = read_ascii_stl(a.stl)
    allv = np.concatenate(list(solids.values())) * a.scale
    lo, hi = allv.min(0) - 0.002, allv.max(0) + 0.002
    out = solids[a.outlet] * a.scale
    oc = out.mean(0)
    # inside point: the outlet disc's centre moved 2 mm towards the airway's centre of mass
    centre = allv.mean(0)
    inside = oc + 0.002 * (centre - oc) / np.linalg.norm(centre - oc)
    if a.inside_mm:            # a point known to be inside (e.g. the deepest airway voxel): a curved outlet's centre
        inside = np.array(a.inside_mm) * a.scale       # can lie outside the lumen, and the mesher then keeps the box
    c = a.case
    os.makedirs(f"{c}/constant/triSurface", exist_ok=True)
    write_scaled_stl(a.stl, f"{c}/constant/triSurface/airway.stl", a.scale)

    h = a.cell_mm / 1000.0
    n = np.maximum(1, np.round((hi - lo) / h)).astype(int)
    w(f"{c}/system/blockMeshDict", HEADER.format(cls="dictionary", obj="blockMeshDict") + f"""
convertToMeters 1;
vertices
(
    ({lo[0]} {lo[1]} {lo[2]}) ({hi[0]} {lo[1]} {lo[2]}) ({hi[0]} {hi[1]} {lo[2]}) ({lo[0]} {hi[1]} {lo[2]})
    ({lo[0]} {lo[1]} {hi[2]}) ({hi[0]} {lo[1]} {hi[2]}) ({hi[0]} {hi[1]} {hi[2]}) ({lo[0]} {hi[1]} {hi[2]})
);
blocks ( hex (0 1 2 3 4 5 6 7) ({n[0]} {n[1]} {n[2]}) simpleGrading (1 1 1) );
boundary ( background {{ type wall; faces ((0 4 7 3) (1 2 6 5) (0 1 5 4) (3 7 6 2) (0 3 2 1) (4 5 6 7)); }} );
""")
    lv = a.level
    w(f"{c}/system/snappyHexMeshDict", HEADER.format(cls="dictionary", obj="snappyHexMeshDict") + f"""
castellatedMesh true; snap true; addLayers {"true" if a.layers else "false"};
geometry
{{
    airway.stl {{ type triSurfaceMesh; name airway;
        regions {{ {" ".join(f"{r} {{ name {r}; }}" for r in levels)} }} }}
}};
castellatedMeshControls
{{
    maxLocalCells 20000000; maxGlobalCells 60000000; minRefinementCells 0; nCellsBetweenLevels 3;
    maxLoadUnbalance 0.1;
    features ();
    refinementSurfaces
    {{
        airway {{ level ({min(levels.values())} {min(levels.values())});
            regions {{ {chr(10).join(f"{r} {{ level ({l} {l}); patchInfo {{ type {'wall' if r in walls else 'patch'}; }} }}"
                                     for r, l in levels.items())} }} }}
    }};
    resolveFeatureAngle 30;
    refinementRegions {{}};
    locationInMesh ({inside[0]} {inside[1]} {inside[2]});
    allowFreeStandingZoneFaces true;
}};
snapControls {{ nSmoothPatch 3; tolerance 2.0; nSolveIter 50; nRelaxIter 5; nFeatureSnapIter 10;
    implicitFeatureSnap true; explicitFeatureSnap false; multiRegionFeatureSnap false; }};
addLayersControls {{ relativeSizes true; layers {{ {f"{a.wall} {{ nSurfaceLayers {a.layers}; }}" if a.layers else ""} }}; expansionRatio 1.2; finalLayerThickness 0.3; minThickness 0.1;
    nGrow 0; featureAngle 60; nRelaxIter 3; nSmoothSurfaceNormals 1; nSmoothNormals 3; nSmoothThickness 10;
    maxFaceThicknessRatio 0.5; maxThicknessToMedialRatio 0.3; minMedialAxisAngle 90; nBufferCellsNoExtrude 0;
    nLayerIter 50; }};
meshQualityControls {{ maxNonOrtho 65; maxBoundarySkewness 20; maxInternalSkewness 4; maxConcave 80; minVol 1e-30;
    minTetQuality 1e-30; minArea -1; minTwist 0.02; minDeterminant 0.001; minFaceWeight 0.05; minVolRatio 0.01;
    minTriangleTwist -1; nSmoothScale 4; errorReduction 0.75; }};
mergeTolerance 1e-6;
""")
    q = a.flow_lpm / 60000.0                                     # m^3/s
    settle = "" if not a.settle_tol else (
        "    settle { type runTimeControl; libs (utilityFunctionObjects); satisfiedAction end;\n"
        "             conditions { pOutSettled { type average; functionObject pOut; fields (areaAverage(p));\n"
        f"             tolerance {a.settle_tol}; window {a.settle_window}; windowType approximate; }} }} }}\n")
    probes = "" if not a.probe_mm else (
        "    ports { type probes; libs (sampling); fields (p); writeControl timeStep; writeInterval 50;\n"
        "            probeLocations (" + " ".join(f"({x * a.scale} {y * a.scale} {z * a.scale})" for x, y, z in a.probe_mm)
        + "); }\n")
    w(f"{c}/system/controlDict", HEADER.format(cls="dictionary", obj="controlDict") + f"""
application simpleFoam; startFrom latestTime; startTime 0; stopAt endTime; endTime {a.iterations}; deltaT 1;
writeControl timeStep; writeInterval {a.iterations}; purgeWrite 1; writeFormat ascii; writePrecision 8;
runTimeModifiable true;
functions
{{
    pIn  {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 50;
           regionType patch; name {a.inlet}; operation areaAverage; fields (p); writeFields false; log false; }}
    pOut {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 50;
           regionType patch; name {a.outlet}; operation areaAverage; fields (p); writeFields false; log false; }}
    qOut {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 50;
           regionType patch; name {a.outlet}; operation sum; fields (phi); writeFields false; log false; }}
{settle}{probes}}}
""")
    w(f"{c}/system/fvSchemes", HEADER.format(cls="dictionary", obj="fvSchemes") + """
ddtSchemes { default steadyState; }
gradSchemes { default GRAD; }
divSchemes { default none; div(phi,U) bounded Gauss linearUpwind grad(U); div((nuEff*dev2(T(grad(U))))) Gauss linear; }
laplacianSchemes { default Gauss linear SNGRAD; }
interpolationSchemes { default linear; }
snGradSchemes { default SNGRAD; }
SSTSCHEMES""".replace("GRAD;", ("Gauss linear;" if a.accurate_schemes else "cellLimited Gauss linear 1;"), 1)
       .replace("SNGRAD", "corrected" if a.accurate_schemes else "limited 0.5")
       .replace("SSTSCHEMES", "wallDist { method meshWave; }\n" if a.sst else "")
       .replace("div((nuEff", "div(phi,k) bounded Gauss limitedLinear 1; div(phi,omega) bounded Gauss limitedLinear 1; "
                "div((nuEff" if a.sst else "div((nuEff"))
    w(f"{c}/system/fvSolution", HEADER.format(cls="dictionary", obj="fvSolution") + """
solvers
{
    p { solver GAMG; smoother GaussSeidel; tolerance 1e-7; relTol 0.05; }
    U { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-8; relTol 0.1; }
}
""" + (ROBUST if a.robust else DEFAULT))
    if a.sst:
        fs = open(f"{c}/system/fvSolution").read()
        fs = fs.replace("    U { solver", '    "(k|omega)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-8; '
                        'relTol 0.1; }\n    U { solver', 1).replace("equations { U ", 'equations { "(k|omega)" 0.5; U ', 1)
        open(f"{c}/system/fvSolution", "w").write(fs)
    w(f"{c}/constant/transportProperties", HEADER.format(cls="dictionary", obj="transportProperties") +
      "transportModel Newtonian;\nnu 1.5e-05;\n")
    TURB = ("simulationType RAS;\nRAS { model kOmegaSST; turbulence on; printCoeffs off; }\n" if a.sst
            else "simulationType laminar;\n")
    w(f"{c}/constant/momentumTransport", HEADER.format(cls="dictionary", obj="momentumTransport") +
      TURB)
    w(f"{c}/constant/turbulenceProperties", HEADER.format(cls="dictionary", obj="turbulenceProperties") + TURB)
    if a.sst:  # room air: k 1e-6 m2/s2, nut/nu ~ 1 -> omega = k / nu
        for fld, dim, val, wbc in (("k", "[0 2 -2 0 0 0 0]", 1e-6, "kqRWallFunction; value uniform 1e-12"),
                                   ("omega", "[0 0 -1 0 0 0 0]", 1e-6 / 1.5e-5, "omegaWallFunction; value uniform 1"),
                                   ("nut", "[0 2 -1 0 0 0 0]", 0, "nutLowReWallFunction; value uniform 0")):
            inl = ("calculated; value uniform 0" if fld == "nut" else f"inletOutlet; inletValue uniform {val}; value uniform {val}")
            outl = "calculated; value uniform 0" if fld == "nut" else f"inletOutlet; inletValue uniform {val}; value uniform {val}"
            w(f"{c}/0/{fld}", HEADER.format(cls="volScalarField", obj=fld) + f"""
dimensions {dim};
internalField uniform {val};
boundaryField
{{
    #includeEtc "caseDicts/setConstraintTypes"
    {" ".join(f"{r} {{ type {wbc}; }}" for r in walls)}
    {a.inlet} {{ type {inl}; }}
    {a.outlet} {{ type {outl}; }}
}}
""")
    w(f"{c}/0/U", HEADER.format(cls="volVectorField", obj="U") + f"""
dimensions [0 1 -1 0 0 0 0];
internalField uniform (0 0 0);
boundaryField
{{
    #includeEtc "caseDicts/setConstraintTypes"
    {" ".join(f"{r} {{ type noSlip; }}" for r in walls)}
    {a.inlet} {{ type pressureInletOutletVelocity; value uniform (0 0 0); }}
    {a.outlet} {{ type flowRateOutletVelocity; volumetricFlowRate {q:.9e}; value uniform (0 0 0); }}
}}
""")
    w(f"{c}/0/p", HEADER.format(cls="volScalarField", obj="p") + f"""
dimensions [0 2 -2 0 0 0 0];
internalField uniform 0;
boundaryField
{{
    #includeEtc "caseDicts/setConstraintTypes"
    {" ".join(f"{r} {{ type zeroGradient; }}" for r in walls)}
    {a.inlet} {{ type totalPressure; p0 uniform 0; value uniform 0; }}
    {a.outlet} {{ type zeroGradient; }}
}}
""")
    w(f"{c}/case.json", __import__("json").dumps(dict(stl=os.path.abspath(a.stl), flow_lpm=a.flow_lpm, scale=a.scale,
                                                       cell_mm=a.cell_mm, level=a.level, inside_point=inside.tolist(),
                                                       inlet=a.inlet, outlet=a.outlet, wall=a.wall,
                                                       walls=walls, levels=levels, probes_mm=a.probe_mm, layers=a.layers, accurate_schemes=a.accurate_schemes, sst=a.sst), indent=1))
    print(f"case {c}: background {n.tolist()} cells of {a.cell_mm} mm, surface level {lv} "
          f"({a.cell_mm / 2 ** lv:.3f} mm), inside point {np.round(inside * 1000, 1).tolist()} mm, Q {a.flow_lpm} L/min")


if __name__ == "__main__":
    main()
