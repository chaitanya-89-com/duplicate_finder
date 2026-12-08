"""Timing check for large files.   Run:  python -m tests.benchmark [rows]   (default 100000)"""
import io
import random
import sys
import time

import numpy as np
import pandas as pd

from core.dedupe import build_split
from core.io_utils import build_export, load_table


def make_data(n: int) -> pd.DataFrame:
    rng = np.random.default_rng(1)
    ids = rng.integers(0, int(n * 0.9), n)  # ~10%+ repeated ids
    return pd.DataFrame({
        "SNo.": np.arange(1, n + 1),
        "Empid": [f"EMP{i:06d}" for i in ids],
        "empname": [f"Name {i % 5000}" for i in ids],
        "Phone": rng.integers(6_000_000_000, 9_999_999_999, n),
        "email": [f"user{i}@example.com" for i in ids],
        "booth": [f"NG-D{rng.integers(1, 40):02d}-B{rng.integers(1, 25):03d}" for _ in range(n)],
    })


def timed(label, fn):
    t = time.perf_counter()
    out = fn()
    print(f"{label:<38}{time.perf_counter() - t:8.2f} s")
    return out


def main(n: int) -> None:
    print(f"rows: {n:,}")
    df = make_data(n)
    buf = io.BytesIO()
    timed("write test .xlsx (setup only)", lambda: df.to_excel(buf, index=False, engine="xlsxwriter"))
    table = timed("load .xlsx (once per upload)", lambda: load_table(buf.getvalue(), "t.xlsx"))
    df = table.df
    split = timed("find duplicates (Submit click)", lambda: build_split(df, ["Empid"], True, "first"))
    print(f"   -> {split.n_originals:,} originals, {split.n_duplicates:,} duplicates, {split.n_groups:,} groups")

    dup_keys = [k for k in split.group_keys if len(split.group_duplicates(k))][:1000]
    def swaps():
        for k in dup_keys:
            split.promote(k, int(split.group_duplicates(k)[0]))
    timed(f"{len(dup_keys)} swaps (per-click cost x1000)", swaps)
    timed("page redraw: counts + one page", lambda: (split.n_originals, split.original_rows()[:500],
                                                     [split.group_duplicates(k) for k in split.group_keys[:10]]))
    originals = timed("select Original rows", lambda: df.iloc[split.original_rows()])
    duplicates = timed("select Duplicate rows (grouped)", lambda: df.iloc[split.duplicate_rows_grouped()])
    timed("export CSV zip (Prepare download)", lambda: build_export(originals, duplicates, "csv_zip"))
    timed("export Excel (Prepare download)", lambda: build_export(originals, duplicates, "xlsx"))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 100_000)
