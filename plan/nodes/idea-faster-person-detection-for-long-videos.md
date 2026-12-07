---
type: "idea"
title: "Faster person detection for long videos"
status: "new"
area: "pipeline"
serves:
  - "[[tissue-animation]]"
source: "session 2026-12-07"
updated: "2026-12-07"
---
# Faster person detection for long videos

HSMR's ViTDet detector takes ~0.7 s per frame (9 of 14 minutes for 710 frames). Detecting every few frames and interpolating boxes, or a lighter detector, would cut it; outputs must be re-checked against the full run.
