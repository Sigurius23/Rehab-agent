---
type: "test"
title: "Within-region fat pattern: HIT's layout scaled to the true amounts, against MRI"
status: "planned"
area: "person-model"
parent: "[[tissue-animation]]"
expected: "Proposal (to be detailed before approval): once each region's fat is scaled to the subject's MRI amount, HIT's local fat-thickness map follows the subject's own map better than the cohort-average map does"
source: "owner 2026-12-05"
updated: "2026-12-05"
---
# Within-region fat pattern: HIT's layout scaled to the true amounts, against MRI

**Planned 2026-12-05; not yet detailed or approved.** The animation spreads each region's fat (from DXA or the tape
model) using HIT's pattern. This test asks whether that pattern is the person's, or only a plausible one.
- **Data:** HIT's MRI subjects. Not the 40 test subjects of [[t-tissue-hit-mri]] alone; which subjects are fair to
  use (HIT was trained on the others) is part of the design.
- **Idea:** per subject, scale HIT's fat layer so each region holds the MRI's amount, then compare its local thickness
  (on the body surface, e.g. per SMPL vertex) with the MRI's local thickness. Baselines: the cohort-average thickness
  pattern scaled the same way, and a uniform layer.
- **Why it matters:** a correct total in the wrong places would still mislead someone looking at their belly versus
  their flanks.
