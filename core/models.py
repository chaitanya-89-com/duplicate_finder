"""State of one duplicate-separation run.

Everything is stored as *row numbers* (positions in the loaded table), never as
copies of the data. That keeps a swap an O(1) operation, even for lakhs of rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class SplitState:
    n_rows: int
    cols: list[str]
    keep_mode: str
    normalize: bool
    group_keys: list[str]                 # keys of groups that have duplicates, sorted
    members: dict[str, np.ndarray]        # group key -> row numbers in file order
    is_orig: np.ndarray                   # bool array, True = row is in Original list
    orig_by_key: dict[str, int]           # group key -> row currently acting as original
    skipped_blank: int = 0                # rows ignored because all selected cells were blank
    version: int = 0                      # increases on every change (used to invalidate exports)

    _init_is_orig: np.ndarray = field(init=False, repr=False)
    _init_orig_by_key: dict[str, int] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._init_is_orig = self.is_orig.copy()
        self._init_orig_by_key = dict(self.orig_by_key)

    # ------------------------------------------------------------ counts
    @property
    def n_groups(self) -> int:
        return len(self.group_keys)

    @property
    def n_originals(self) -> int:
        return int(np.count_nonzero(self.is_orig))

    @property
    def n_duplicates(self) -> int:
        return self.n_rows - self.n_originals

    # ------------------------------------------------------------ row lookups
    def original_rows(self) -> np.ndarray:
        """Row numbers in the Original list, in file order."""
        return np.flatnonzero(self.is_orig)

    def duplicate_rows_grouped(self) -> np.ndarray:
        """Row numbers in the Duplicate list, grouped by key (then file order)."""
        parts = [m[~self.is_orig[m]] for m in (self.members[k] for k in self.group_keys)]
        parts = [p for p in parts if len(p)]
        return np.concatenate(parts) if parts else np.empty(0, dtype=np.int64)

    def group_original(self, key: str) -> int | None:
        return self.orig_by_key.get(key)

    def group_duplicates(self, key: str) -> np.ndarray:
        m = self.members[key]
        return m[~self.is_orig[m]]

    # ------------------------------------------------------------ actions
    def promote(self, key: str, row: int) -> None:
        """Make `row` the original of its group; the previous original becomes a duplicate."""
        members = self.members.get(key)
        if members is None or row not in members:
            raise ValueError("Row does not belong to this duplicate group.")
        if self.is_orig[row]:
            return  # already the original, nothing to do
        old = self.orig_by_key.get(key)
        if old is not None:
            self.is_orig[old] = False
        self.is_orig[row] = True
        self.orig_by_key[key] = int(row)
        self.version += 1

    def reset(self) -> None:
        """Undo every swap."""
        self.is_orig = self._init_is_orig.copy()
        self.orig_by_key = dict(self._init_orig_by_key)
        self.version += 1
