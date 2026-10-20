#!/usr/bin/env python3
"""Build the Parquet cache the explorer reads from.

Run once after cloning, and again whenever the ``.txt.gz`` files change:

    python prepare_data.py

This reads each ``data/*.txt.gz``, keeps only the columns the app plots, casts
them to float32 / categorical, and writes ``data/parquet/*.parquet``. The app
falls back to the gzipped TSVs when the cache is absent, so this step is an
optimisation rather than a requirement -- but it takes dataset loads on the
large tables from several seconds down to well under one.
"""

import argparse
import os
import time

import sceps_data as sd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="rewrite Parquet files that already exist",
    )
    parser.add_argument(
        "--compression",
        default="zstd",
        help="Parquet compression codec (default: zstd)",
    )
    args = parser.parse_args()

    files = sd.list_data_files()
    if not files:
        raise SystemExit(f"No .txt.gz files found in {sd.DATA_DIR}")

    os.makedirs(sd.PARQUET_DIR, exist_ok=True)
    total_in = total_out = 0.0

    for filename in files:
        out_path = sd.parquet_path(filename)
        if os.path.exists(out_path) and not args.force:
            print(f"skip   {os.path.basename(out_path)} (already exists)")
            continue

        started = time.time()
        df = sd.read_source(filename)
        df.to_parquet(
            out_path,
            engine="pyarrow",
            compression=args.compression,
            index=False,
        )
        del df

        in_mb = os.path.getsize(os.path.join(sd.DATA_DIR, filename)) / 1e6
        out_mb = os.path.getsize(out_path) / 1e6
        total_in += in_mb
        total_out += out_mb
        print(
            f"wrote  {os.path.basename(out_path):<48} "
            f"{in_mb:6.0f} MB -> {out_mb:5.0f} MB  ({time.time() - started:.1f}s)"
        )

    if total_out:
        print(f"\nTotal: {total_in:.0f} MB of TSV -> {total_out:.0f} MB of Parquet")
    print(f"Cache directory: {sd.PARQUET_DIR}")


if __name__ == "__main__":
    main()
