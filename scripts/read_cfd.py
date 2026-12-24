#!/usr/bin/env python3
"""Read original CFD waveforms or the published Parquet equivalent. No resampling."""
import argparse
import csv
import math
from pathlib import Path

COUNTS = (388, 76, 481, 89, 451, 274, 544, 525)
CLASSES = tuple(f"F{i}" for i in range(8))
BEARINGS = ("normal", "inner_ring_fault", "outer_ring_fault", "missing_balls")
GEARS = ("normal", "defective")
LENGTH = 4096


def metadata(label, index):
    number = CLASSES.index(label)
    return dict(source_file=label + ".csv", row_index=index, chid=1,
                fault_class=label, bearing_condition=BEARINGS[number // 2],
                gear_condition=GEARS[number % 2])


def parse_wave(s, where):
    """Require exactly one terminal separator and no empty or nonfinite samples."""
    if not isinstance(s, str) or not s.endswith(";"):
        raise ValueError(f"{where}: missing terminal semicolon")
    fields = s[:-1].split(";")
    if len(fields) != LENGTH:
        raise ValueError(f"{where}: got {len(fields)} samples, expected {LENGTH}")
    try:
        values = list(map(float, fields))
    except ValueError as exc:
        raise ValueError(f"{where}: empty or invalid sample ({exc})") from exc
    if not all(map(math.isfinite, values)):
        raise ValueError(f"{where}: nonfinite sample")
    return values


def iter_csv(root, label):
    """Yield records as dictionaries. Row indices exclude the header."""
    if label not in CLASSES:
        raise ValueError(f"Unknown class {label}")
    path = Path(root) / (label + ".csv")
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f, strict=True)
        header = next(rows, None)
        if header != ["chid", "wave"]:
            raise ValueError(f"{path}: expected chid,wave, got {str(header)[:100]}")
        for i, row in enumerate(rows):
            where = f"{path.name} row_index={i}"
            if len(row) != 2 or row[0] != "1":
                raise ValueError(f"{where}: expected two columns and chid=1")
            yield dict(metadata(label, i), wave=parse_wave(row[1], where))


def iter_parquet(root):
    """Stream the Hub file without building a full in-memory matrix."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError("Install PyArrow with python -m pip install pyarrow") from exc
    schema = pa.schema([(k, pa.int64() if isinstance(v, int) else pa.string())
                        for k, v in metadata("F0", 0).items()] +
                       [("wave", pa.list_(pa.float64()))])
    with pq.ParquetFile(Path(root) / "cfd.parquet") as pqfile:
        if not pqfile.schema_arrow.equals(schema, check_metadata=False):
            raise ValueError(f"Unexpected Parquet schema: {pqfile.schema_arrow}")
        for batch in pqfile.iter_batches(batch_size=32):
            for row in batch.to_pylist():
                wave = row["wave"]
                if (wave is None or len(wave) != LENGTH or
                        not all(v is not None and math.isfinite(v) for v in wave)):
                    raise ValueError(f"Invalid wave at {row['source_file']}:{row['row_index']}")
                yield row


def read_signal(root, label="F0", index=0, parquet=False):
    if label not in CLASSES or not 0 <= index < COUNTS[CLASSES.index(label)]:
        raise ValueError(f"Invalid class or row index: {label}:{index}")
    rows = iter_parquet(root) if parquet else iter_csv(root, label)
    expected = metadata(label, index)
    try:
        for row in rows:
            if (row["source_file"], row["row_index"]) == (label + ".csv", index):
                if any(row[k] != v for k, v in expected.items()):
                    raise ValueError(f"Incorrect metadata at {label}:{index}")
                return row
    finally:
        rows.close()
    raise ValueError(f"Missing record: {label}:{index}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, nargs="?", default=Path("."))
    p.add_argument("--label", choices=CLASSES, default="F0")
    p.add_argument("--index", type=int, default=0, help="Zero-based row within class")
    p.add_argument("--parquet", action="store_true", help="Use cfd.parquet (requires PyArrow)")
    args = p.parse_args()
    try:
        row = read_signal(args.root, args.label, args.index, args.parquet)
        wave = row.pop("wave")
        print(row)
        print(f"samples={len(wave)} first_5={wave[:5]}")
    except (OSError, ValueError, csv.Error) as exc:
        p.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
