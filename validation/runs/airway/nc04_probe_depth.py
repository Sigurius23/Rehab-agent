"""Post hoc: sample a finished NC04 case at several probe depths along each port axis (no new solve).
Writes CASE/system/probeDepth, a functions dict for `postProcess -dict system/probeDepth -latestTime`.
    python -I nc04_probe_depth.py PATCHES_JSON CASE_DIR [DEPTH_MM ...]   (default 0.2 0.5 1 2 3)
Probe order: depth-major, ports in nc04_patches.json order."""
import json, sys
import numpy as np

patches, case = sys.argv[1], sys.argv[2]
depths = [float(d) for d in sys.argv[3:]] or [0.2, 0.5, 1.0, 2.0, 3.0]
ports = json.load(open(patches))["ports"]
pts = [np.array(p["wall_point"]) - d * np.array(p["axis"]) for d in depths for p in ports]
loc = " ".join("(%.6f %.6f %.6f)" % tuple(x * 1e-3) for x in pts)
open(f"{case}/system/probeDepth", "w").write(
    "FoamFile { version 2.0; format ascii; class dictionary; object probeDepth; }\n"
    f"functions {{ depth {{ type probes; libs (sampling); fields (p); probeLocations ({loc}); }} }}\n")
json.dump({"depths_mm": depths, "ports": [p["name"] for p in ports]}, open(f"{case}/probeDepth.json", "w"))
print(len(pts), "probes")
