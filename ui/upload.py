"""Step 1: upload. The file is parsed once and the table is kept in session state."""
from __future__ import annotations

import logging
import time

import streamlit as st

import config
from core import io_utils
from core.errors import DataError
from ui import state

log = logging.getLogger(__name__)


def _file_id(uploaded) -> object:
    # Streamlit gives every upload a unique id; fall back to name+size on older versions
    return getattr(uploaded, "file_id", None) or (uploaded.name, uploaded.size)


def _load(uploaded, file_id, sheet: str | None) -> state.Dataset:
    t0 = time.perf_counter()
    loaded = io_utils.load_table(uploaded.getvalue(), uploaded.name, sheet)
    return state.Dataset(
        file_id=file_id,
        filename=uploaded.name,
        sheets=loaded.sheets,
        sheet=loaded.sheet,
        df=loaded.df,
        load_seconds=time.perf_counter() - t0,
    )


def render_upload() -> state.Dataset | None:
    uploaded = st.file_uploader("1. Upload your Excel / CSV file", type=config.SUPPORTED_EXTENSIONS)
    if uploaded is None:
        state.clear_all()
        return None

    file_id = _file_id(uploaded)

    if uploaded.size > config.MAX_FILE_MB * 1024 * 1024:
        st.error(f"File is larger than {config.MAX_FILE_MB} MB.")
        return None

    failed = state.get_failed()
    if failed and failed[0] == file_id:      # do not re-parse a file that already failed
        st.error(failed[1])
        return None

    ds = state.get_dataset()
    try:
        if ds is None or ds.file_id != file_id:        # new file -> parse once
            with st.spinner("Reading file…"):
                ds = _load(uploaded, file_id, None)
            state.set_dataset(ds)

        if len(ds.sheets) > 1:
            choice = st.selectbox(
                "Select the sheet to check", ds.sheets,
                index=ds.sheets.index(ds.sheet), key=f"sheet_{file_id}",
            )
            if choice != ds.sheet:                      # sheet changed -> parse that sheet once
                with st.spinner("Reading sheet…"):
                    ds = _load(uploaded, file_id, choice)
                state.set_dataset(ds)
    except DataError as exc:
        state.set_failed(file_id, str(exc))
        st.error(str(exc))
        return None
    except Exception:
        log.exception("Unexpected error while loading %s", uploaded.name)
        msg = "Something went wrong while reading the file. Check that it is a valid Excel/CSV file."
        state.set_failed(file_id, msg)
        st.error(msg)
        return None

    return ds
