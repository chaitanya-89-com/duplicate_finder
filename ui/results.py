"""Results screen: counts, download panel, Original tab, Duplicate tab."""
from __future__ import annotations

import logging

import streamlit as st

import config
from core import io_utils
from core.errors import DataError
from core.models import SplitState
from ui import confirm, groups, state

log = logging.getLogger(__name__)


def render_results(ds: state.Dataset, split: SplitState) -> None:
    st.divider()
    flash = state.pop_flash()
    if flash:
        st.toast(flash, icon="✅")
    confirm.show_pending(ds.df)

    st.caption("Results for column(s): " + ", ".join(split.cols))

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total records", f"{split.n_rows:,}")
    m2.metric("Original records", f"{split.n_originals:,}")
    m3.metric("Duplicate records", f"{split.n_duplicates:,}")
    m4.metric("Duplicate groups", f"{split.n_groups:,}")
    if split.skipped_blank:
        st.caption(f"ℹ️ {split.skipped_blank:,} row(s) had blank values in every selected column "
                   "and were left in the Original list.")

    _render_download(ds, split)

    tab_orig, tab_dup = st.tabs(["Original Records", "Duplicate Records (grouped)"])
    with tab_orig:
        _render_originals(ds, split)
    with tab_dup:
        groups.render_groups(ds.df, split)


def _render_download(ds: state.Dataset, split: SplitState) -> None:
    """The file is built only when the user asks for it, never on a normal page refresh."""
    st.subheader("Download")
    c1, c2, c3 = st.columns([2, 1, 1])
    fmt_label = c1.radio("Format", list(io_utils.EXPORT_FORMATS), horizontal=True)
    fmt = io_utils.EXPORT_FORMATS[fmt_label]
    c3.button("↩ Reset all swaps", on_click=state.on_reset)

    if c2.button("Prepare download", type="primary"):
        try:
            with st.spinner("Building file…"):
                originals = ds.df.iloc[split.original_rows()]
                duplicates = ds.df.iloc[split.duplicate_rows_grouped()]
                file = io_utils.build_export(originals, duplicates, fmt)
            state.set_export(state.PreparedExport(split.version, fmt, file))
        except DataError as exc:
            st.error(str(exc))
        except Exception:
            log.exception("Export failed")
            st.error("Could not build the download file.")

    prepared = state.get_export()
    if prepared is None:
        return
    if prepared.version == split.version and prepared.fmt == fmt:
        size_mb = len(prepared.file.data) / 1e6
        st.download_button(f"⬇️ Download {prepared.file.filename} ({size_mb:.1f} MB)",
                           data=prepared.file.data, file_name=prepared.file.filename,
                           mime=prepared.file.mime)
    else:
        st.info("You changed the swaps or the format since the file was prepared. "
                "Click **Prepare download** again.")


def _render_originals(ds: state.Dataset, split: SplitState) -> None:
    rows = split.original_rows()
    if len(rows) == 0:
        st.info("The Original list is empty.")
        return
    c1, c2 = st.columns(2)
    size = c1.selectbox("Rows per page", config.ORIGINALS_PER_PAGE_OPTIONS,
                        index=config.ORIGINALS_PER_PAGE_DEFAULT_INDEX)
    pages = max(1, -(-len(rows) // size))
    page = c2.number_input("Page", min_value=1, max_value=pages, value=1, step=1, key="orig_page")
    start, end = (page - 1) * size, min(page * size, len(rows))
    st.caption(f"Showing rows {start + 1:,}–{end:,} of {len(rows):,} (only this page is sent to the browser).")
    st.dataframe(ds.df.iloc[rows[start:end]])
