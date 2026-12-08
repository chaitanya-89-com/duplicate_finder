import unittest

import pandas as pd

from core.dedupe import build_split


def make(mode="first"):
    df = pd.DataFrame({"id": ["A", "A", "A", "B", "C", "C"]})
    return build_split(df, ["id"], False, mode)


class PromoteTests(unittest.TestCase):
    def test_promote_swaps_with_current_original(self):
        s = make("first")
        self.assertEqual(s.group_original("A"), 0)
        s.promote("A", 2)
        self.assertEqual(s.group_original("A"), 2)
        self.assertEqual(list(s.group_duplicates("A")), [0, 1])
        self.assertEqual(s.n_originals, 3)  # count never changes in first/last mode

    def test_promote_back_and_forth(self):
        s = make("first")
        s.promote("A", 1)
        s.promote("A", 0)
        self.assertEqual(s.group_original("A"), 0)

    def test_promote_in_none_mode_adds_one_original(self):
        s = make("none")
        before = s.n_originals
        s.promote("C", 5)
        self.assertEqual(s.n_originals, before + 1)
        self.assertEqual(list(s.group_duplicates("C")), [4])

    def test_promote_current_original_is_a_noop(self):
        s = make("first")
        v = s.version
        s.promote("A", 0)
        self.assertEqual(s.version, v)

    def test_promote_wrong_group_raises(self):
        s = make("first")
        with self.assertRaises(ValueError):
            s.promote("A", 4)  # row 4 belongs to group C
        with self.assertRaises(ValueError):
            s.promote("Z", 0)

    def test_version_increases_on_change(self):
        s = make("first")
        v = s.version
        s.promote("A", 1)
        self.assertGreater(s.version, v)

    def test_reset_restores_initial_split(self):
        s = make("last")
        initial = list(s.original_rows())
        s.promote("A", 0)
        s.promote("C", 4)
        s.reset()
        self.assertEqual(list(s.original_rows()), initial)
        self.assertEqual(s.group_original("A"), 2)

    def test_duplicates_are_grouped_by_key(self):
        s = make("first")
        self.assertEqual(list(s.duplicate_rows_grouped()), [1, 2, 5])


if __name__ == "__main__":
    unittest.main()
