# Expected result: van Strien 2021 NC04 benchmark (pre-registered)

Approved by the owner on 2026-12-09, before any NC04 result was read.

- Case: NC04 replica CFD surface (journal supplement S4), laminar steady, 15 L/min, room-air
  hemisphere at ambient total pressure, fixed flow out of the nasopharynx extension;
  OpenFOAM simpleFoam --robust, 0.25 mm cells at the airway wall (case NC04_q15_c4_L4_np8).
- Quantity: ambient-to-port pressure drop at the posterior ports P1 and P2
  (probe 0.5 mm inside the wall at each port; kinematic p x 1.2 kg/m^3).
- Reference: measured on the printed replica, Table II: P1 10.17 Pa, P2 23.07 Pa.
- Expected: each within +/-25 % of the measured value
  (P1 7.63-12.71 Pa, P2 17.30-28.84 Pa). Both must hold to pass.
- Only a run flagged reliable (continuity < 1e-3, settled) is scored.
- For context, not scored: the authors' Fluent laminar CFD gave 12.42 and 26.09 Pa.

## Result (2026-12-09): expected result NOT met

Run NC04_q15_c4_L4_np8: 2.00 M cells, 2000 iterations, reliable (continuity 6.7e-4, outlet drift 0.1 %),
32 min on 8 processes. Probe values converged to 4 digits over the last 100 iterations.

| Port | OpenFOAM | Measured | Difference | Range | Verdict | Authors' Fluent CFD |
|---|---|---|---|---|---|---|
| P1 | 13.74 Pa | 10.17 Pa | +35.1 % | 7.63-12.71 | fail | 12.42 Pa (ours +10.6 %) |
| P2 | 29.70 Pa | 23.07 Pa | +28.7 % | 17.30-28.84 | fail | 26.09 Pa (ours +13.8 %) |

Ambient-to-outlet drop 34.8 Pa (resistance 0.139 Pa s/ml). Both CFD codes over-predict the replica; ours by
about 12 % more than theirs. Not tested yet (post hoc, would be labelled as such): mesh refinement on this case,
probe depth / port averaging, and the base plane treated as wall.

## Post hoc (not pre-registered; verdict above unchanged)

Run 2026-12-09, one case at a time, 8 MPI processes. Errors are relative to measured; median over all 16 ports.

| Case | Cells | Reliable | P1 | P2 | Median err |
|---|---|---|---|---|---|
| base, 15 L/min | 2.00 M | yes | +35.1% | +28.7% | +31.4% |
| finer mesh (2.8 mm bg, 0.175 mm wall), 15 L/min | 4.37 M | yes | +37.9% | +29.2% | +36.5% |
| 10 L/min | 2.00 M | yes | +43.0% | +31.2% | +39.3% |
| 20 L/min | 2.00 M | no (continuity 1.1e-3) | +35.9% | +24.2% | +23.5% |
| BACK plane open, 15 L/min | 1.98 M | no (continuity 1.2e-3) | +35.1% | +28.7% | +31.2% |

What this shows: the mesh is converged (more than twice the cells moved P1 by 2%), and opening the BACK plane changes nothing. Our overprediction is largest at low flow, which points to the comparison itself (the measurement, the port geometry or the probe position) rather than to resolution.

### Probe depth (post hoc, no new solve)

The finished fields were re-sampled at 0.2-3 mm inside the wall along each port axis (`nc04_probe_depth.py`,
`nc04_depth_compare.py`). Median error over ports at 15 L/min: 0.2 mm +30.9 %, 0.5 mm +31.4 %, 1 mm +32.9 %,
2 mm +36.6 %, 3 mm +40.2 %. At 10 L/min the values run from +39.2 % to +42.8 %. Deeper probes leave the lumen at
some ports, so n falls from 16 to 9. Probe position therefore does not explain the offset; at the wall it is
smallest and still about +31 %.

### Numerics and wall layers (post hoc, 15 L/min, base mesh)

| Case | Cells | Reliable | P1 | P2 | Median err |
|---|---|---|---|---|---|
| unlimited gradients + full non-orthogonal correction (`--accurate-schemes`) | 2.00 M | yes | +34.5 % | +27.3 % | +30.6 % |
| 3 prism layers on the airway wall (`--layers 3`, all 420 k wall faces, 0.19 mm total) | 3.22 M | yes | +32.1 % | +24.8 % | +30.5 % |

Neither changes the picture (median within 1 point of the base +31.4 %). With mesh, domain base, probe depth, schemes
and wall layers ruled out, the remaining offset most likely lies outside the numerics: the printed replica against the
CFD surface (print tolerance, surface roughness, port tubes) or the measurement and its pressure reference. The
authors' own CFD shows the same sign (+22 % / +13 % at P1/P2).

### Lumen geometry (post hoc)

**Print file vs CFD surface** (`nc04_wall_offset.py`): over 1.77 M airway-wall triangles (99 % matched within 1 mm), the
registered print model's lumen wall sits on the CFD surface: area-weighted mean offset −0.04 mm. In the narrow
passages (local half-width < 1.5 mm, 54 % of the wall area) the mean is 0.000 mm; the ±0.1-0.25 mm spread is
faceting of the coarse print file. The two supplement files describe the same lumen.

**Sensitivity to a wider lumen** (`nc04_dilate.py`, airway wall moved 0.1 mm out of the fluid, 2.05 M cells, reliable):
P1 11.43 Pa (+12.4 %), P2 25.75 Pa (+11.6 %), median over 16 ports +11.1 % (base +31.4 %). The ambient-to-outlet drop
fell only 5 % (34.8 → 33.0 Pa).

What this shows: the port pressures are very sensitive to lumen width. A 0.1 mm widening, which is within typical
SLA print and post-processing tolerance, removes about two thirds of the offset; about 0.15 mm would remove it all. That makes a
print-vs-file difference the most plausible explanation, and it would also explain why the authors' own CFD reads
high. It is not proof: the physical replica was not scanned. Tuning the offset to fit the data would be calibration,
not validation, so no offset is adopted. The pre-registered verdict stays NOT met.

### One widening across all flows (post hoc)

Same 0.1 mm-wider lumen at the other measured flows (2.05 M cells, both reliable). Median error over 16 ports:

| Flow | Base | Lumen +0.1 mm | Change |
|---|---|---|---|
| 10 L/min | +39.3 % | +15.9 % | −23 points |
| 15 L/min | +31.4 % | +11.1 % | −20 points |
| 20 L/min | +23.5 % (base run marginally unreliable) | +4.8 % | −19 points |

The widening lowers the error by a similar amount at every flow, as a geometry cause should, but it does not remove the
flow trend: the simulation stays ~11 points worse at 10 than at 20 L/min. Pressure-flow exponents (P ∝ Q^n, 10-20
L/min): measured P1 1.71, P2 1.84; simulated base 1.64 / 1.76, widened 1.65 / 1.77. The measurement rises more
steeply with flow than any laminar run, i.e. it has a larger inertial share than the model. Plausible extra
contributors are print surface roughness or disturbances the steady laminar model leaves out. A uniform widening
cannot produce that. So print tolerance is the best single explanation for most of the offset, but not the whole
story. The pre-registered verdict stays NOT met.

### k-ω SST on the widened lumen (post hoc)

Steady k-ω SST (`build_case.py --sst`: room-air inflow k = 1e-6 m²/s², ν_t/ν ≈ 1, wall-resolved), 0.1 mm-wider lumen,
2.05 M cells, all three reliable. Median error over 16 ports: 10 L/min +15.9 %, 15 L/min +11.1 %, 20 L/min +4.7 %,
the same as laminar to within 0.1 points (P1 5.86 / 11.43 / 18.42 Pa). The model leaves the flow laminar at these
flows, so the measured steeper pressure-flow curve (exponent 1.71 at P1 against 1.65) is not explained by RANS turbulence.
What remains (print surface roughness, unsteady jets, or the measurement) cannot be tested with the open data.
That closes the numerical and model checks on NC04. The pre-registered verdict stays NOT met.
