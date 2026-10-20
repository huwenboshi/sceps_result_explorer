"""Shared data layer for the scEPS result explorer.

Both ``app.py`` and ``prepare_data.py`` import this module so that the column
selection and dtypes used to build the Parquet cache can never drift from the
ones the app expects to read back.
"""

import os

import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PARQUET_DIR = os.path.join(DATA_DIR, "parquet")

STATISTICS = ["OMEGA_DIFF", "OMEGA_GWAS", "OMEGA_CONTROL", "OMEGA_REST", "OMEGA_OVERALL"]

DATASET_CONFIG = {
    "SEAAD": {
        "label_col": "Subclass",
        "hover_cols": ["Class", "Subclass", "Supertype"],
    },
    "TGen": {
        "label_col": "meta_manualAnnotation1",
        "hover_cols": ["cellCompartment", "meta_manualAnnotation1"],
    },
    "ROSMAP": {
        "label_col": "cell.type",
        "hover_cols": ["cell.type", "state"],
    },
}

FILE_ORDER = [
    "SEAAD_CS",
    "SEAAD_ADPRS",
    "SEAAD_MSPRS",
    "SEAAD_PDPRS",
    "TGen_IPF.",
    "TGen_IPFPRS",
    "TGen_COPDPRS",
    "TGen_FEV1FVC",
    "ROSMAP_CS",
]


def get_dataset_prefix(filename):
    for prefix in DATASET_CONFIG:
        if filename.startswith(prefix):
            return prefix
    return None


def list_data_files():
    all_files = sorted(f for f in os.listdir(DATA_DIR) if f.endswith(".txt.gz"))
    ordered = []
    for prefix in FILE_ORDER:
        for f in all_files:
            if f.startswith(prefix) and f not in ordered:
                ordered.append(f)
    return ordered


def columns_for(filename):
    """Return (numeric_cols, label_cols) that the app actually plots.

    Everything else in the source table -- the ``CELL`` barcodes, the Z scores,
    the per-FDR significance flags and the run metadata -- is dropped. On the
    1.2M-cell SEAAD table that is the difference between a 530 MB and an 86 MB
    in-memory frame.
    """
    config = DATASET_CONFIG[get_dataset_prefix(filename)]

    numeric = ["UMAP_1", "UMAP_2"]
    for stat in STATISTICS:
        numeric.extend([stat, f"SE_{stat}", f"P_Z_{stat}"])

    labels = list(dict.fromkeys(config["hover_cols"] + [config["label_col"]]))
    return numeric, labels


def parquet_path(filename):
    return os.path.join(PARQUET_DIR, filename[: -len(".txt.gz")] + ".parquet")


def has_parquet(filename):
    return os.path.exists(parquet_path(filename))


def _source_header(path):
    import gzip

    with gzip.open(path, "rt") as handle:
        return handle.readline().rstrip("\n").split("\t")


def read_source(filename):
    """Parse a gzipped TSV with pyarrow, keeping only the plotted columns.

    pyarrow's CSV reader is multithreaded and converts straight into Arrow
    buffers, which is roughly twice as fast as ``pandas.read_csv`` here and
    peaks at about half the memory.
    """
    import pyarrow.csv as pacsv

    path = os.path.join(DATA_DIR, filename)
    numeric, labels = columns_for(filename)

    # include_columns raises on anything absent from the file, so intersect
    # with the real header first and let the caller cope with gaps.
    present = set(_source_header(path))
    numeric = [c for c in numeric if c in present]
    labels = [c for c in labels if c in present]

    table = pacsv.read_csv(
        path,
        read_options=pacsv.ReadOptions(use_threads=True),
        parse_options=pacsv.ParseOptions(delimiter="\t"),
        convert_options=pacsv.ConvertOptions(include_columns=numeric + labels),
    )
    df = table.to_pandas()
    del table
    return _shrink(df, numeric, labels)


def _shrink(df, numeric, labels):
    """Downcast to float32 / category, and fix the column order."""
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    for col in labels:
        df[col] = df[col].astype("category")
    return df[numeric + labels]


def load_dataset(filename):
    """Load a dataset, preferring the Parquet cache written by prepare_data.py."""
    cached = parquet_path(filename)
    if os.path.exists(cached):
        return pd.read_parquet(cached)
    return read_source(filename)
