#!/usr/bin/env python3
"""Unpack an arXiv e-print (an untrusted download) into a new, empty directory.

    python3 -I publications/safe_extract.py SOURCE_FILE OUT_DIR

The source is either a tar archive or a single gzipped .tex file. Absolute paths,
'..', links pointing outside OUT_DIR and device files are refused. Nothing from
the archive is ever run.
"""
import gzip
import os
import sys
import tarfile

src, out = sys.argv[1], sys.argv[2]
if os.path.exists(out) and os.listdir(out):
    sys.exit(f"{out} is not empty")
os.makedirs(out, exist_ok=True)
try:
    with tarfile.open(src, "r:*") as tf:
        tf.extractall(out, filter="data")
except tarfile.ReadError:
    with gzip.open(src) as g, open(os.path.join(out, "main.tex"), "wb") as f:
        f.write(g.read())
for root, _, files in os.walk(out):
    for name in sorted(files):
        p = os.path.join(root, name)
        print(f"{os.path.getsize(p):10d}  {os.path.relpath(p, out)}")
