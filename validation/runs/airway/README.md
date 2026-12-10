# Airway simulation (prototype)

Airflow through a nasal airway surface with OpenFOAM, plus what-ifs for a swollen or decongested lining. The first
geometry is a generic template, not a person: the **Carleton standardised nasal cavity** (one side, built from CT of
30 adults; Liu et al. 2009, J Appl Physiol; CC-BY 4.0; downloaded from
[Borealis](https://borealisdata.ca/dataset.xhtml?persistentId=doi:10.5683/SP3/T4FYPY), kept in
`~/rehab-agent-data/airway/`, not in this repository). Background and sources: `docs/research-airway-simulation.md`.

| File | What it does |
|---|---|
| `build_case.py` | STL with wall, inlet and outlet patches -> OpenFOAM v2412 case: snappyHexMesh, steady laminar simpleFoam at a set inhaled flow; records pressure on inlet and outlet |
| `run_case.sh` | meshes and solves one case, serial or MPI (`run_case.sh CASE NPROCS`), and writes `summary.json` (pressure drop, resistance, reliability) |
| `make_pipe.py` | straight-pipe geometry for verification against the exact laminar solution |
| `sections.py` | cross-sectional area and perimeter along the airway (what acoustic rhinometry measures); smallest sections |
| `pressure_profile.py` | cell pressure averaged in slabs along the airway; where the pressure is lost (flow bottlenecks) |
| `regional_swell.py` | swelling or decongestion of the lining inside one region (blend of the surface and its `surfaceInflate` version, shift capped at the target thickness) |
| `plot_airway.py` | figure: cross-section, pressure along the airway, pressure-flow curve, swelling |
| `seg_pharynx.py` | pharynx from a 3D speech MRI volume (slice-wise tracing, leak guard, optional volume-preserving smoothing) -> STL with INLET/OUTLET/WALL; areas, slice overlap, joins logged |
| `nrrd_io.py` | minimal NRRD reader (raw or gzip) for the NasalSeg CT volumes |
| `nasalseg_surface.py` | nostril-to-throat airway from NasalSeg CT labels -> STL with INLET (nostrils), OUTLET (lowest slice), WALL; volume-preserving smoothing; deepest-voxel inside point for meshing |
| `lbm_airway.py` | GPU lattice-Boltzmann comparison solver (PyTorch, D3Q19 regularised BGK, sparse fluid-only storage, optional Smagorinsky); pipe check and NasalSeg geometry |
| `nc04_register.py`, `nc04_ports.py`, `nc04_patches.py`, `nc04_compare.py`, `nc04_probe_depth.py`, `nc04_wall_offset.py`, `nc04_dilate.py` | van Strien 2021 NC04 benchmark: register the print model onto the CFD surface, find the 16 port tubes, write the labelled STL and probe points |
| `su2_case.py` | SU2 comparison case from the same STL (gmsh tetrahedra, incompressible laminar; su2 conda env) |
| `plot_postures.py` | figure: throat cross-section and volume by tongue position, scan and repeat |

Environment: `conda create -p ~/rehab-agent-data/airway/envs/openfoam -c conda-forge openfoam=2412` (no system
install). Runs: about 5-15 minutes each at ~0.5 M cells on one core; a nose-to-throat CT case (~1.6 M cells) takes
~80 minutes on one core or ~25 minutes on 4.

**MPI:** the conda-forge build links the dummy Pstream by RPATH; the MPI one ships in `lib/mpich-3.3`. `run_case.sh`
with NPROCS > 1 preloads it for the OpenFOAM tools only (`mpirun -np N env LD_PRELOAD=.../libPstream.so tool
-parallel`; preloading it for mpirun itself fails), decomposes the background mesh with scotch, meshes in parallel and
copies the initial fields to each processor (processor patches come from `setConstraintTypes`).

**Resources:** one nose-to-throat case at a time, 25 GB address-space cap (`ulimit -v 25000000`); three in parallel at
level 2 ran a 60 GB machine out of memory. Long runs go in their own `systemd-run --user` unit so that a crash of the
calling app does not take them down.

## Checks so far
### Measured benchmark: van Strien 2021 NC04 replica (2026-12-09): expected result not met

Pre-registered (owner-approved) target: ambient-to-port pressure drop within ±25 % of the replica measurement at both
posterior ports, 15 L/min laminar. OpenFOAM (2.0 M cells, 0.25 mm at the wall, reliable): P1 13.74 Pa vs 10.17
measured (+35 %), P2 29.70 vs 23.07 (+29 %). The authors' own Fluent laminar CFD gave 12.42 / 26.09 (+22 % / +13 %),
so both codes over-predict the replica and ours sits 11-14 % above theirs at P1/P2 (7 % median over all 16 ports). Details: `EXPECTED_nc04.md`.

Post hoc (not pre-registered): a 4.4 M-cell mesh (0.175 mm at the wall) moved P1 by +2 % and the 16-port median by +5 points
(towards a larger error, so refinement does not explain the offset); opening the domain's flat base changed nothing
(that run just missed the reliability rule); at 10 L/min the over-prediction grows (median +39 % over 16 ports,
vs +31 % at 15 and +24 % at 20 L/min, the last from a run that just missed the reliability rule). Unlimited schemes and 3 wall layers change it by about 1 point and probe depth by −0.5 to +9 points (0.2-3 mm, deeper
is worse), so the offset is not numerical. The print file matches the CFD lumen (mean offset 0.00 mm in the narrow passages), but widening the
lumen by 0.1 mm drops the port error to +11 %: a print wider than its file is a plausible cause (one sensitivity run,
direction assumed, replica not scanned; measurement error remains an alternative). The same widening lowers the error by 19-23 points at 10/15/20 L/min (+16 / +11 / +5 %), but a flow trend
remains that k-ω SST does not change (it stays laminar here). See `EXPECTED_nc04.md`.


- **Solver:** straight 10 mm pipe, Re 71: simulated pressure drop 0.190 Pa vs 0.192 Pa for Poiseuille plus the
  laminar entrance loss (1 %).
- **Mesh:** template at 15 L/min, 0.5 mm vs 0.25 mm surface cells: 17.35 vs 17.58 Pa (1.3 %).
- **Shape of the pressure-flow curve:** exponent 1.68 between 7.5 and 15 L/min; nasal CFD typically reports 1.5-1.6
  and an in-vitro model 1.8.
- **Swelling thickness** is measured, not assumed: area change divided by perimeter along the passage (surfaceInflate
  asked for 1 mm gave 0.86 mm uniformly).
- **Run reliability:** `summary.json` records the local continuity error and the outlet-pressure drift over the last
  10 % of iterations; `reliable` is true only if continuity < 1e-3 and the run converged or drifted < 1 %. All nasal
  cases reported as converged below pass; the three marked "no" fail.
- **Not checked against measurement:** no rhinometry for this geometry; any personal use needs that test first.

## Results on the template (2026-12-07, one side, 15 L/min unless stated)

| Case | Pressure drop | Resistance (Pa per ml/s) | Converged | Where most pressure is lost |
|---|---|---|---|---|
| no swelling, 7.5 L/min | 5.5 Pa | 0.044 | yes | nasal valve (13-17 mm from the nostril tip) |
| no swelling | 17.6 Pa | 0.070 | yes | nasal valve; ~11 of 17.6 Pa in the front 25 mm |
| no swelling, 30 L/min | ~63 Pa | ~0.13 | no (steady laminar does not settle) | - |
| cavity lining decongested 0.5 mm | 13.9 Pa | 0.056 | yes | nasal valve |
| cavity lining swollen 0.5 mm | 32.5 Pa | 0.130 | yes | nasal valve, then the cavity behind it |
| whole lining swollen 0.49 mm | 40.4 Pa | 0.162 | yes | nasal valve and rear cavity |
| cavity lining swollen 1.0 mm | ~165 Pa | ~0.66 | no: meatuses nearly closed, under-resolved | rear cavity (z about -18 mm) |
| whole lining swollen 0.86 mm | ~226 Pa | ~0.90 | no: as above | rear cavity |

Reading: the nasal valve dominates the healthy template; half a millimetre of swelling in the cavity nearly doubles
resistance; about a millimetre closes the narrow side passages and moves the bottleneck backwards. Cases marked
"no" need a finer mesh (or transient runs) before their numbers mean anything. Figure: `docs/figures/airway_template.png`.

## Tongue position (USC speech MRI, sub001, 2026-12-08)

Data: Lim et al. 2021 (Sci Data), figshare 10.6084/m9.figshare.13725546, one subject's 3D scans (kept in
`~/rehab-agent-data/airway/usc_speech_mri/`). Box x 62-136, y 70-96, z 18-62 voxels (pharynx behind the tongue, 92 mm),
`--method track --start-yz 17 22 --window 4`, same for every scan.

| Posture | Volume ml (scan / repeat) | Narrowest slice mm² | Narrowest 5 mm mean mm² |
|---|---|---|---|
| quiet breathing | 4.9 / 4.8 | 23 / 17 | 30 / 26 |
| /i/ 'beet' (tongue high, forward) | 5.6 / 5.5 | 3 / 8 | 7 / 15 |
| /u/ 'boot' (tongue high, back) | 5.3 / 6.1 | 8 / 8 | 12 / 12 |
| /a/ 'pot' (tongue low, back) | 4.5 / 4.5 | 9 / 11 | 15 / 23 |
| teeth clenched | 4.6 / 4.2 | 11 / 9 | 18 / 21 |
| breath held | 3.7 / 4.4 | 9 / 9 | 16 / 12 |

Flow (breathing scan, robust solver):

| Surface | 3 L/min | 7.5 L/min | Reliable |
|---|---|---|---|
| voxel surface (no smoothing) | 34 Pa | ~214 Pa | no (continuity 1e-3 / 7e-2) |
| smoothed, sigma 0.8 voxel | 19 Pa | - | no (continuity 4e-3) |
| smoothed, sigma 1.2 voxel | 13 Pa | ~68 Pa | no (continuity 2e-3 / 4e-2) |
| 1D estimate (Poiseuille + one velocity head) | ~3 Pa | 12-16 Pa | - |

Reading: volume tracks tongue position and repeats; the narrowest point and the pressure drop do not. The lumen behind
the epiglottis is ~2 voxels wide, so the result depends on how the voxel staircase is smoothed, not on the person.
Flow on these scans is not used further; it needs a scan at 0.5-0.8 mm (or a transient solver at higher flows).
Figure: `docs/figures/airway_postures.png`.

Corrections on the way: (1) a fixed 25-voxel cap in the tracing cut every section above 39 mm² to its dark core
(volumes ~40 % low; now `--max-area-mm2`, default 400); (2) the first posture run reported 3.1 kPa at 7.5 L/min with
peak 72 m/s and continuity error 4.3, i.e. a non-conserving solver state, which led to the reliability flag above.

## Nose to throat (NasalSeg CT, P004, 2026-12-08)

Public head CT with expert labels (NasalSeg, 130 people, 0.59 x 0.59 x 1.5 mm; Zenodo 12177181, CC BY 4.0; kept in
`~/rehab-agent-data/airway/nasalseg/`). P004: nasal cavities plus pharynx down to the lower scan edge, 41.5 ml,
nostrils 304 mm², outlet 240 mm², watertight. Unsmoothed voxel surface, level 1 (0.25 mm surface cells), steady
laminar, 15 L/min, `--robust`, fixed 1000 iterations.

| Run | Cells | Pressure drop | Continuity | Mesh | Solve | Wall | Speed-up | Peak RAM |
|---|---|---|---|---|---|---|---|---|
| serial | 1,574,050 | 9.51 Pa | 4.6e-4 | 5.8 min | 77 min | 83 min | 1.0 | 6.5 GB* |
| MPI 4 | 1,573,168 | 9.53 Pa (+0.25 %) | 3.4e-4 | 2.5 min | 23 min | 25.5 min | 3.3 | 5.0 GB |
| MPI 8 | 1,574,022 | 9.49 Pa (-0.12 %) | 4.5e-4 | 1.7 min | 17 min | 18.7 min | 4.5 | 5.8 GB |

*a leftover mesher overlapped the first ~20 s of this run, so this may be slightly high.

All three pass the reliability check. The three pressure drops lie within 0.4 %, inside the outlet pressure's own
±0.6 % swing between iterations, so MPI gives the same answer. Core-hours per case: 1.4 (serial), 1.7 (4), 2.5 (8):
4 processes is the efficient choice (82 % parallel efficiency vs 56 % at 8).

Corrections on the way: (1) the first attempt meshed the box around the airway (4.5 M cells) because the inside point
was outside the lumen; the point is now the deepest airway voxel; (2) default SIMPLE settings left continuity at
3.1e-3 after 700 iterations (fails the check); `--robust` passes; (3) the parallel decomposition must skip fields
(`decomposePar -no-fields`), as the background mesh has none of the airway patches.

**Mesh check (2026-12-08):** background 0.35 mm, surface 0.175 mm (ratio 1.43), 3,575,963 cells, 8 processes, 1500
iterations: **9.43 Pa** (continuity 2.2e-4, drift 0.7 %, reliable), 57 min, peak 14.6 GB. Against 9.49-9.53 Pa on
1.57 M cells this is a change of about 1 %, so level 1 at 0.5 mm is mesh-converged for the pressure drop.

Not yet: smoothed variants of P004 (sigma 0.7, 1.0 voxel), other people.

### GPU comparison (lattice Boltzmann, P004, 2026-12-08)

`lbm_airway.py`, own code on the installed PyTorch/CUDA (RTX 5090 Laptop), same CT mask, flow and boundary types.
Pipe check (10 mm, Re 71): developed pressure gradient within 0.25-1.7 % of Hagen-Poiseuille across versions.

| Grid | Fluid nodes | Pressure drop | Wall time | GPU memory |
|---|---|---|---|---|
| 0.30 mm, Smagorinsky 0.1 | 1.5 M | 13.41 Pa | 5.6 min | 0.9 GB |
| 0.25 mm, laminar | 2.6 M | 12.52 Pa | 9.4 min | 1.5 GB |
| 0.25 mm, Smagorinsky 0.1 | 2.6 M | 12.78 Pa | 10.1 min | 1.5 GB |
| 0.20 mm, Smagorinsky 0.1 | 5.2 M | 12.00 Pa | 20.6 min | 2.9 GB |
| 0.17 mm, Smagorinsky 0.1 | ~8.4 M | ~11.8 Pa (unstable at step 93k, nearly settled) | 36 min | ~5 GB |
| OpenFOAM level 1, 4 cores | 1.57 M cells | 9.53 Pa | 25.5 min | 5 GB RAM |

Reading: the GPU result falls with grid refinement but levels off near 11.5-12 Pa, 20-25 % above OpenFOAM; at equal
run time it is not more accurate, and finer grids become unstable (tau -> 0.5). OpenFOAM's mesh check (9.43 Pa on 3.6 M cells, about 1 %
below level 1) rules out an under-resolved OpenFOAM, so the gap is the GPU solver's stair-step walls.
Getting stable took five boundary fixes (equilibrium inlet -> anti-bounce-back; total pressure only for inflow;
uniform and fixed-profile velocity outlets -> static-pressure outlet tuned by a flow controller, because the throat cut
has two separate pieces); runs and logs in `~/rehab-agent-data/airway/lbm/`. Not used for results.

### SU2 comparison (independent finite-volume code, P004, 2026-12-08): not working yet

`su2_case.py` (SU2 8.5.0 and gmsh from conda-forge in `~/rehab-agent-data/airway/envs/su2`, 3.0 GB). Same STL,
tetrahedral mesh. Status:
- pressure inlet + mass-flow outlet (as OpenFOAM): diverged at ~100 iterations even with CFL 5 and outlet damping;
- velocity inlet + pressure outlet: converged on a deliberately coarse 0.9 mm mesh (85 k nodes) to 141 Pa, with 19 %
  less mass leaving than entering (nostril-rim nodes taken as wall), i.e. far from resolved; diverged on 0.5 mm
  (496 k nodes) at ~250 iterations; gmsh failed to build 0.35 mm under the 25 GB address-space cap.
Tuning round 2 (0.5 mm, 3.09 M tetrahedra, velocity scaled ×1.125 for the rim nodes): first order 1000 iterations
178 Pa; second order from that restart with the Venkatakrishnan limiter (CFL ≤ 20) diverged; with weighted
least-squares gradients and CFL ≤ 5, 3000 iterations, it settled at 118.8 Pa (drift 1.3 %) but with 28 % more mass
leaving than entering. OpenFOAM gives 9.4 Pa on the same surface. Finer tetrahedral meshes are out of reach here (gmsh
HXT crashes at 0.35 mm within 25 GB), so SU2 is parked: no SU2 number is usable for the comparison.
