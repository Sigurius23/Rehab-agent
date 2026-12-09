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
