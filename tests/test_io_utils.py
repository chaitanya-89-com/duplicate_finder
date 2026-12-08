import io
import unittest
import zipfile

import pandas as pd

from core.errors import DataError
from core.io_utils import build_export, load_table


def xlsx_bytes(sheets: dict) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
        for name, df in sheets.items():
            df.to_excel(w, sheet_name=name, index=False)
    return buf.getvalue()


class LoadTests(unittest.TestCase):
    def test_load_xlsx_with_two_sheets(self):
        data = xlsx_bytes({"One": pd.DataFrame({"a": [1, 2]}), "Two": pd.DataFrame({"b": [3]})})
        t = load_table(data, "f.xlsx")
        self.assertEqual(t.sheets, ["One", "Two"])
        self.assertEqual(t.sheet, "One")
        t2 = load_table(data, "f.xlsx", "Two")
        self.assertEqual(list(t2.df.columns), ["b"])

    def test_load_csv(self):
        t = load_table("a,b\n1,x\n2,y\n".encode("utf-8-sig"), "f.csv")
        self.assertEqual(len(t.df), 2)
        self.assertEqual(t.sheets, [])

    def test_load_csv_cp1252(self):
        t = load_table("name\nJosé\n".encode("cp1252"), "f.csv")
        self.assertEqual(t.df["name"][0], "José")

    def test_errors(self):
        with self.assertRaises(DataError):
            load_table(b"", "f.csv")
        with self.assertRaises(DataError):
            load_table(b"a,b\n", "f.csv")                 # header only
        with self.assertRaises(DataError):
            load_table(b"not an excel file", "f.xlsx")    # corrupt

    def test_repeated_headers_are_made_unique_by_pandas(self):
        t = load_table(b"a,a\n1,2\n", "f.csv")
        self.assertEqual(list(t.df.columns), ["a", "a.1"])

    def test_index_is_reset(self):
        t = load_table(b"a\n1\n2\n3\n", "f.csv")
        self.assertEqual(list(t.df.index), [0, 1, 2])


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.orig = pd.DataFrame({"id": ["A", "B"], "note": ["=1+1", "http://x.com"]})
        self.dup = pd.DataFrame({"id": ["A"], "note": ["x"]})

    def test_xlsx_roundtrip_and_text_is_not_turned_into_formula(self):
        f = build_export(self.orig, self.dup, "xlsx")
        self.assertTrue(f.filename.endswith(".xlsx"))
        sheets = pd.read_excel(io.BytesIO(f.data), sheet_name=None)
        self.assertEqual(list(sheets), ["Original Records", "Duplicate Records"])
        self.assertEqual(sheets["Original Records"]["note"][0], "=1+1")
        self.assertEqual(len(sheets["Duplicate Records"]), 1)

    def test_csv_zip(self):
        f = build_export(self.orig, self.dup, "csv_zip")
        with zipfile.ZipFile(io.BytesIO(f.data)) as zf:
            self.assertEqual(sorted(zf.namelist()), ["duplicate_records.csv", "original_records.csv"])
            got = pd.read_csv(zf.open("original_records.csv"), encoding="utf-8-sig")
        self.assertEqual(len(got), 2)

    def test_unknown_format(self):
        with self.assertRaises(DataError):
            build_export(self.orig, self.dup, "pdf")


if __name__ == "__main__":
    unittest.main()
