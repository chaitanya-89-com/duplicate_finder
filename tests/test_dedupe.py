import unittest

import pandas as pd

from core.dedupe import KeepMode, build_split
from core.errors import DataError


def sample():
    return pd.DataFrame({
        "id":    ["A", "B", "A", "C", "a ", "B", "A"],
        "booth": ["1", "2", "1", "3", "1", "9", "1"],
    })


class BuildSplitTests(unittest.TestCase):
    def test_first_mode_keeps_first_copy(self):
        s = build_split(sample(), ["id", "booth"], normalize=False, keep_mode="first")
        # A|1 appears at rows 0, 2, 6 -> row 0 stays original
        self.assertEqual(list(s.original_rows()), [0, 1, 3, 4, 5])
        self.assertEqual(s.n_duplicates, 2)
        self.assertEqual(s.n_groups, 1)

    def test_last_mode_keeps_last_copy(self):
        s = build_split(sample(), ["id", "booth"], False, KeepMode.LAST)
        self.assertEqual(list(s.original_rows()), [1, 3, 4, 5, 6])

    def test_none_mode_moves_every_copy_to_duplicates(self):
        s = build_split(sample(), ["id", "booth"], False, "none")
        self.assertEqual(list(s.original_rows()), [1, 3, 4, 5])
        self.assertEqual(list(s.duplicate_rows_grouped()), [0, 2, 6])
        self.assertIsNone(s.group_original(s.group_keys[0]))

    def test_normalize_ignores_case_and_spaces(self):
        s = build_split(sample(), ["id", "booth"], True, "first")
        self.assertEqual(s.n_duplicates, 3)  # row 4 ("a ") now matches too

    def test_single_column_groups_conflicts(self):
        s = build_split(sample(), ["id"], False, "first")
        self.assertEqual(s.n_groups, 2)  # "A" and "B"

    def test_blank_rows_are_never_duplicates(self):
        df = pd.DataFrame({"x": [None, None, "", "  ", "k", "k"]})
        s = build_split(df, ["x"], True, "first")
        self.assertEqual(s.skipped_blank, 4)
        self.assertEqual(s.n_duplicates, 1)  # only the two "k" rows

    def test_partial_blank_still_compared(self):
        df = pd.DataFrame({"a": ["x", "x"], "b": [None, None]})
        s = build_split(df, ["a", "b"], True, "first")
        self.assertEqual(s.n_duplicates, 1)

    def test_no_duplicates(self):
        s = build_split(pd.DataFrame({"x": [1, 2, 3]}), ["x"], True, "first")
        self.assertEqual(s.n_groups, 0)
        self.assertEqual(s.n_duplicates, 0)
        self.assertEqual(len(s.duplicate_rows_grouped()), 0)

    def test_invalid_input(self):
        with self.assertRaises(DataError):
            build_split(sample(), [], True, "first")
        with self.assertRaises(DataError):
            build_split(sample(), ["nope"], True, "first")
        with self.assertRaises(ValueError):
            build_split(sample(), ["id"], True, "bogus")

    def test_every_row_is_in_exactly_one_list(self):
        for mode in ("first", "last", "none"):
            s = build_split(sample(), ["id", "booth"], True, mode)
            self.assertEqual(s.n_originals + s.n_duplicates, len(sample()))


if __name__ == "__main__":
    unittest.main()
