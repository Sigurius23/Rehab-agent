# Airway simulation (prototype)

Airflow through a nasal airway surface with OpenFOAM, plus what-ifs for a swollen or decongested lining. The first
geometry is a generic template, not a person: the **Carleton standardised nasal cavity** (one side, built from CT of
30 adults; Liu et al. 2009, J Appl Physiol; CC-BY 4.0; downloaded from
[Borealis](https://borealisdata.ca/dataset.xhtml?persistentId=doi:10.5683/SP3/T4FYPY), kept in
`~/rehab-agent-data/airway/`, not in this repository). Background and sources: `docs/research-airway-simulation.md`.

| File | What it does |
|---|---|
| `build_case.py` | STL with wall, inlet and outlet patches -> OpenFOAM v2412 case: snappyHexMesh, steady laminar simpleFoam at a set inhaled flow; records pressure on inlet and outlet |
| `run_case.sh` | meshes and solves one case (serial: the conda-forge build has no MPI) and writes `summary.json` (pressure drop, resistance) |
| `make_pipe.py` | straight-pipe geometry for verification against the exact laminar solution |
| `sections.py` | cross-sectional area and perimeter along the airway (what acoustic rhinometry measures); smallest sections |
| `pressure_profile.py` | cell pressure averaged in slabs along the airway; where the pressure is lost (flow bottlenecks) |
| `regional_swell.py` | swelling or decongestion of the lining inside one region (blend of the surface and its `surfaceInflate` version, shift capped at the target thickness) |
| `plot_airway.py` | figure: cross-section, pressure along the airway, pressure-flow curve, swelling |

Environment: `conda create -p ~/rehab-agent-data/airway/envs/openfoam -c conda-forge openfoam=2412` (no system
install). Runs: about 5-15 minutes each at ~0.5 M cells on one core.

## Checks so far

- **Solver:** straight 10 mm pipe, Re 71: simulated pressure drop 0.190 Pa vs 0.192 Pa for Poiseuille plus the
  laminar entrance loss (1 %).
- **Mesh:** template at 15 L/min, 0.5 mm vs 0.25 mm surface cells: 17.35 vs 17.58 Pa (1.3 %).
- **Shape of the pressure-flow curve:** exponent 1.68 between 7.5 and 15 L/min; nasal CFD typically reports 1.5-1.6
  and an in-vitro model 1.8.
- **Swelling thickness** is measured, not assumed: area change divided by perimeter along the passage (surfaceInflate
  asked for 1 mm gave 0.86 mm uniformly).
- **Not checked against measurement:** no rhinometry for this geometry; any personal use needs that test first.
