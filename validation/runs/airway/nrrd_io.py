"""Minimal NRRD reader (gzip or raw, little-endian; enough for the NasalSeg files): header parsed as text, data
with numpy. No third-party NRRD package and nothing in the file is executed.

    from nrrd_io import read_nrrd; vol, hdr = read_nrrd(path)   # vol indexed [x, y, z] as in the file (LPS)
"""
from __future__ import annotations

import gzip
import re

import numpy as np

TYPES = {"short": "<i2", "int16": "<i2", "unsigned char": "u1", "uchar": "u1", "uint8": "u1", "int": "<i4",
         "float": "<f4", "unsigned short": "<u2", "ushort": "<u2"}


def read_nrrd(path):
    raw = open(path, "rb").read()
    k = raw.index(b"\n\n")
    hdr = {}
    for line in raw[:k].decode("ascii", "replace").splitlines()[1:]:
        if line.startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        hdr[key.strip()] = val.strip().lstrip("=").strip()
    body = raw[k + 2:]
    if hdr.get("encoding") in ("gzip", "gz"):
        body = gzip.decompress(body)
    elif hdr.get("encoding") != "raw":
        raise ValueError(f"encoding {hdr.get('encoding')} not supported")
    sizes = [int(s) for s in hdr["sizes"].split()]
    vol = np.frombuffer(body, dtype=TYPES[hdr["type"]]).reshape(sizes[::-1]).transpose(2, 1, 0)
    dirs = [[float(v) for v in d.split(",")] for d in re.findall(r"\(([^)]*)\)", hdr["space directions"])]
    hdr["spacing_mm"] = [float(np.linalg.norm(d)) for d in dirs]
    hdr["origin_mm"] = [float(v) for v in re.findall(r"\(([^)]*)\)", hdr["space origin"])[0].split(",")]
    return vol, hdr
