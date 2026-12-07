# Study testing ground: iteration log

Rules: development studies (`role: development`, `used_to_build_model: true`) are for finding and fixing gaps and are
never evidence. Fresh holdout studies are scored only with an owner-approved, committed pre-registration. Every
run is also in the hash-chained `runs.jsonl`. Coverage (`study_sim coverage`) uses predictions only, so it never
spends a fresh study.

## Round 1 (2026-12-07)

**Coverage before** (6 studies, `coverage0.json`, term exercised if switching it off moves a prediction >= 0.1 kg):
not exercised: training builds lean, protein x training, sleep -> muscle building, sleep -> intake.
Fixed first: common random numbers in `_draw` and a glycogen switch, so coverage is not Monte Carlo noise.

**Development studies added** (complementary to the gaps): Villareal 2017 (older adults, deficit + training,
6 months), Tasali 2022 (sleep extension, eating freely), Bouchard 1990 (84-day overfeeding; numbers FROM MEMORY,
web search limit reached, verify). Coverage after (`coverage1.json`): sleep -> intake and both training terms now
exercised; still not: protein x training, sleep -> muscle building.

**Results (CRPS kg, twin / 7,700 rule):**
- Villareal: 0.15 / 3.99. Lean -1.18 vs -1.0 and -1.98 vs -1.7: close.
- Tasali: 0.43 / 0.58. Weight effect of sleep far too small: difference -0.18 vs -0.87 kg. The intake effect
  (~130 kcal/day per hour, 1.2 h) gives ~150 kcal/day; the study measured -270 kcal/day.
- Bouchard: 0.83 / 1.07. Weight right (+8.3 vs +8.1) but split wrong: fat +4.2 vs +5.4, lean +4.1 vs +2.7.

**Gaps found, not yet fixed** (next round): (1) sleep -> intake effect too small for an extension of ~1.2 h (check
the per-hour value and the hours in the spec); (2) in a long surplus with ample protein the model puts too much into
lean tissue (Forbes partition at low body fat plus glycogen water); verify Bouchard's numbers first.
Not started: verifying memory-based numbers, a study that exercises protein x training, the fresh holdout set.
