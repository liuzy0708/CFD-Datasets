#!/usr/bin/env python3
"""Verify published CFD bytes and content. Downloads only on explicit request."""
import argparse
import csv
import hashlib
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

from read_cfd import CLASSES, COUNTS, LENGTH, iter_csv, iter_parquet

REV = "711d2415014b0c9fad77019e5910681e45f29459"
BASE = f"https://huggingface.co/datasets/Samlzy/THU-Compound-Fault-Diagnosis/resolve/{REV}/"
HASHES = {
    "F0.csv": "c977e13407b0e91deb7fd84955f268987c21ec8b65d56ca126ef4d221a4f680c",
    "F1.csv": "881fd069acc30ea24aef9284e071bb4e07b4e99f3ff0a4c107bf5fc659e07625",
    "F2.csv": "96e430ce0e758186674e1327632474b5511dc3b4e2765e73a8b6faff5e0a146e",
    "F3.csv": "5de61d3d3ef43eb6465e6f8dce3657a8b85e5f2bbcb43339c83f46e25332dc6b",
    "F4.csv": "6bb48165e4f76baaa1e40e1e6642b34d077fbf5ab36b6f34667b5420a115dda1",
    "F5.csv": "d03077fa3278801f620791fd9d5d98e2bbb08c9d99b29261407867bfad22b716",
    "F6.csv": "cc4f0fa6515533a25695ad822474501865a5fee67a9a26c458f1dae1c7b2aa9f",
    "F7.csv": "e9f565c2bf48933ab9f78ce2236cfab42988daef77c5cea7e415e5a66031f0d5",
    "LICENSE": "1a61ee9c42bdf4c8f6ac9c62fb87e1e71ee2f34b964f844ae931562c4386a271",
    "cfd.parquet": "27324b7538851167d55bc3a4343d9ea209ab0400636da8dfdf7a94d320b86355"
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def fetch(root, names):
    """Fetch missing files from one pinned revision. Never overwrite an existing path."""
    root.mkdir(parents=True, exist_ok=True)
    for name in names:
        path = root / name
        if path.exists():
            if digest(path) != HASHES[name]:
                raise ValueError(f"Refusing to replace {path}: SHA-256 mismatch. Choose a new directory.")
            continue
        print(f"Downloading {name}", flush=True)
        with tempfile.TemporaryDirectory(dir=root) as td:
            tmp = Path(td) / name
            with urlopen(BASE + name, timeout=120) as response, tmp.open("wb") as out:
                shutil.copyfileobj(response, out)
            if digest(tmp) != HASHES[name]:
                raise ValueError(f"Downloaded {name}: SHA-256 mismatch")
            # Use exclusive creation even if another process wrote the file meanwhile.
            with tmp.open("rb") as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst)


def verify(root, hub=False, download=False):
    root = Path(root)
    names = [f"{c}.csv" for c in CLASSES] + ["LICENSE"]
    if hub:
        names.append("cfd.parquet")
    if download:
        fetch(root, names)
    if not root.is_dir():
        raise ValueError(f"Missing directory {root}")
    missing = [n for n in names if not (root / n).is_file()]
    if missing:
        raise ValueError("Missing: " + ", ".join(missing))
    extra = sorted(f.name for f in root.glob("F*.csv") if f.name not in names)
    if extra:
        raise ValueError(f"Unexpected class files: {extra}")
    mismatch = [n for n in names if digest(root / n) != HASHES[n]]
    if mismatch:
        print("SHA-256 mismatch: " + ", ".join(mismatch), flush=True)
    pqrows = iter_parquet(root) if hub else None
    total = 0
    try:
        for label, expected in zip(CLASSES, COUNTS):
            count = 0
            for row in iter_csv(root, label):
                if hub:
                    other = next(pqrows, None)
                    where = f"{label}.csv row_index={count}"
                    if other is None:
                        raise ValueError(f"Parquet ended before {where}")
                    for k, v in row.items():
                        if other[k] != v:
                            if k == "wave":
                                j = next(i for i, (a,b) in enumerate(zip(v, other[k])) if a != b)
                                raise ValueError(f"{where}: Parquet sample {j} differs")
                            raise ValueError(f"{where}: Parquet {k} differs")
                count += 1
            if count != expected:
                raise ValueError(f"{label}: expected {expected} records, got {count}")
            total += count
            print(f"{label}.csv  {count:3d} records x {LENGTH} finite values  chid=1")
        if hub and next(pqrows, None) is not None:
            raise ValueError("Unexpected trailing Parquet rows")
    finally:
        if hub:
            pqrows.close()
    if mismatch:
        raise ValueError("Content checks passed but file bytes differ: " + ", ".join(mismatch))
    print(f"PASS  {total} records, {total * LENGTH:,} samples, {len(names)} SHA-256 checks including LICENSE")
    print("Parquet: schema, labels, row order and all samples match CSV." if hub
          else "CSV-only mode. Use --hub to require and compare cfd.parquet.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, nargs="?", default=Path("."))
    p.add_argument("--hub", action="store_true", help="Require and compare Parquet (PyArrow required)")
    p.add_argument("--download", action="store_true", help="Fetch missing files from the pinned Hub revision")
    args = p.parse_args()
    try:
        verify(args.root, args.hub, args.download)
    except (OSError, ValueError, csv.Error, RuntimeError) as exc:
        p.exit(1, f"FAIL: {exc}\n")


if __name__ == "__main__":
    main()
