"""Reading uploaded tables and writing the result files."""
from __future__ import annotations

import io
import logging
import time
import zipfile
from dataclasses import dataclass

import pandas as pd

import config
from core.errors import DataError

log = logging.getLogger(__name__)


# ------------------------------------------------------------------ reading
@dataclass(frozen=True)
class LoadedTable:
    df: pd.DataFrame
    sheets: list[str]        # empty for CSV
    sheet: str | None        # sheet that was read (None for CSV)


def _fast_excel_engine() -> str | None:
    """'calamine' is several times faster than openpyxl; use it when available."""
    try:
        import python_calamine  # noqa: F401
        major, minor = (int(x) for x in pd.__version__.split(".")[:2])
        return "calamine" if (major, minor) >= (2, 2) else None
    except Exception:
        return None


def _read_excel(data: bytes, sheet: str | None, engine: str | None) -> LoadedTable:
    with pd.ExcelFile(io.BytesIO(data), engine=engine) as xl:
        sheets = list(xl.sheet_names)
        if not sheets:
            raise DataError("The workbook has no sheets.")
        target = sheet if sheet in sheets else sheets[0]
        return LoadedTable(xl.parse(target), sheets, target)


def _read_csv(data: bytes) -> LoadedTable:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return LoadedTable(pd.read_csv(io.BytesIO(data), encoding=encoding), [], None)
        except UnicodeDecodeError:
            continue
    raise DataError("Could not decode the CSV file. Save it as UTF-8 and try again.")


def load_table(data: bytes, filename: str, sheet: str | None = None) -> LoadedTable:
    """Read one sheet (or a CSV) into a clean DataFrame with a 0..n-1 index."""
    if not data:
        raise DataError("The uploaded file is empty.")
    t0 = time.perf_counter()
    try:
        if filename.lower().endswith(".csv"):
            loaded = _read_csv(data)
        else:
            engine = _fast_excel_engine()
            try:
                loaded = _read_excel(data, sheet, engine)
            except DataError:
                raise
            except Exception:
                if engine is None:
                    raise
                log.warning("Fast reader failed, retrying with the default engine", exc_info=True)
                loaded = _read_excel(data, sheet, None)
    except DataError:
        raise
    except Exception as exc:
        log.exception("Could not read %s", filename)
        raise DataError(f"Could not read the file: {exc}") from exc

    df = loaded.df
    if df.shape[1] == 0 or df.empty:
        raise DataError("The selected sheet has no data rows.")

    df.columns = [str(c) for c in df.columns]
    dupes = sorted({c for c in df.columns if list(df.columns).count(c) > 1})
    if dupes:
        raise DataError("Column names must be unique. Repeated: " + ", ".join(dupes))

    df = df.reset_index(drop=True)
    log.info("Loaded %s (%s): %d rows x %d cols in %.2fs",
             filename, loaded.sheet, len(df), df.shape[1], time.perf_counter() - t0)
    return LoadedTable(df, loaded.sheets, loaded.sheet)


# ------------------------------------------------------------------ writing
EXPORT_FORMATS = {
    "Excel (.xlsx, two sheets)": "xlsx",
    "CSV (.zip with two files)": "csv_zip",
}


@dataclass(frozen=True)
class ExportFile:
    filename: str
    mime: str
    data: bytes


def build_export(originals: pd.DataFrame, duplicates: pd.DataFrame, fmt: str) -> ExportFile:
    t0 = time.perf_counter()
    if fmt == "xlsx":
        result = _export_xlsx(originals, duplicates)
    elif fmt == "csv_zip":
        result = _export_csv_zip(originals, duplicates)
    else:
        raise DataError(f"Unknown export format: {fmt}")
    log.info("Built %s export (%d + %d rows, %.1f MB) in %.2fs", fmt, len(originals),
             len(duplicates), len(result.data) / 1e6, time.perf_counter() - t0)
    return result


def _export_xlsx(originals: pd.DataFrame, duplicates: pd.DataFrame) -> ExportFile:
    if max(len(originals), len(duplicates)) > config.EXCEL_MAX_ROWS:
        raise DataError("A sheet would exceed Excel's row limit (1,048,576). Use the CSV format instead.")
    buffer = io.BytesIO()
    # strings_to_*: keep cell text exactly as it is (no auto links or formulas)
    options = {"strings_to_urls": False, "strings_to_formulas": False}
    try:
        with pd.ExcelWriter(buffer, engine="xlsxwriter", engine_kwargs={"options": options}) as writer:
            originals.to_excel(writer, sheet_name="Original Records", index=False)
            duplicates.to_excel(writer, sheet_name="Duplicate Records", index=False)
    except Exception as exc:
        log.exception("Excel export failed")
        raise DataError(f"Could not create the Excel file: {exc}") from exc
    return ExportFile(
        "duplicates_separated.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        buffer.getvalue(),
    )


def _export_csv_zip(originals: pd.DataFrame, duplicates: pd.DataFrame) -> ExportFile:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("original_records.csv", originals.to_csv(index=False).encode("utf-8-sig"))
        zf.writestr("duplicate_records.csv", duplicates.to_csv(index=False).encode("utf-8-sig"))
    return ExportFile("duplicates_separated.zip", "application/zip", buffer.getvalue())
