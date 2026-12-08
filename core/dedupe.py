"""Duplicate detection. Pure pandas/numpy, no UI code."""
from __future__ import annotations

import logging
import time
from enum import Enum

import numpy as np
import pandas as pd

import config
from core.errors import DataError
from core.models import SplitState

log = logging.getLogger(__name__)


class KeepMode(str, Enum):
    FIRST = "first"   # first copy stays Original, the rest are duplicates
    LAST = "last"     # last copy stays Original, the rest are duplicates
    NONE = "none"     # every copy of a repeated record goes to duplicates


def build_keys(df: pd.DataFrame, cols: list[str], normalize: bool) -> tuple[pd.Series, np.ndarray]:
    """Return (key per row, mask of rows whose selected cells are ALL blank).

    Two rows are the same record when their keys are equal, i.e. when every
    selected column matches (AND logic).
    """
    raw = df[cols]
    text = raw.astype(str)
    if normalize:  # ignore upper/lower case and surrounding spaces
        text = text.apply(lambda s: s.str.strip().str.lower())

    blank = raw.isna() | text.apply(lambda s: s.str.strip() == "")
    all_blank = blank.all(axis=1).to_numpy()

    key = text[cols[0]]
    for c in cols[1:]:
        key = key + config.KEY_SEPARATOR + text[c]
    return key, all_blank


def build_split(
    df: pd.DataFrame,
    cols: list[str],
    normalize: bool,
    keep_mode: KeepMode | str,
) -> SplitState:
    """Split the table into Original and Duplicate rows for the chosen columns."""
    if not cols:
        raise DataError("Select at least one column to check for duplicates.")
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise DataError(f"Column(s) not found in the file: {', '.join(map(str, missing))}")
    keep_mode = KeepMode(keep_mode)

    t0 = time.perf_counter()
    n = len(df)
    keys, all_blank = build_keys(df, cols, normalize)

    in_group = keys.duplicated(keep=False).to_numpy() & ~all_blank
    if keep_mode is KeepMode.FIRST:
        is_dup = keys.duplicated(keep="first").to_numpy() & ~all_blank
    elif keep_mode is KeepMode.LAST:
        is_dup = keys.duplicated(keep="last").to_numpy() & ~all_blank
    else:
        is_dup = in_group
    is_orig = ~is_dup

    # group the rows that have at least one twin (singletons never need a group)
    positions = np.flatnonzero(in_group)
    members: dict[str, np.ndarray] = {}
    if len(positions):
        sub = keys.iloc[positions]
        for key, idx in sub.groupby(sub.to_numpy(), sort=True).indices.items():
            members[str(key)] = positions[idx]
    group_keys = sorted(members)

    orig_by_key: dict[str, int] = {}
    for k in group_keys:
        m = members[k]
        orig_rows = m[is_orig[m]]
        if len(orig_rows):
            orig_by_key[k] = int(orig_rows[0])

    state = SplitState(
        n_rows=n,
        cols=list(cols),
        keep_mode=keep_mode.value,
        normalize=normalize,
        group_keys=group_keys,
        members=members,
        is_orig=is_orig,
        orig_by_key=orig_by_key,
        skipped_blank=int(all_blank.sum()),
    )
    log.info("Split %d rows in %.2fs -> %d originals, %d duplicates, %d groups",
             n, time.perf_counter() - t0, state.n_originals, state.n_duplicates, state.n_groups)
    return state
