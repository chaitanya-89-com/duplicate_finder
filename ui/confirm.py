"""Confirmation box shown when the user clicks "Make original"."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import state


def _describe(df: pd.DataFrame, cols: list[str], row: int) -> str:
    return " | ".join("" if pd.isna(df.at[row, c]) else str(df.at[row, c]) for c in cols)


@st.dialog("Confirm change", width="large")
def _confirm_dialog(df: pd.DataFrame, group_key: str, row: int) -> None:
    split = state.get_split()
    if split is None or row not in split.members.get(group_key, []):
        st.warning("This record is no longer part of the current result.")
        if st.button("Close"):
            st.rerun()
        return

    old = split.group_original(group_key)
    if old is None:
        st.write("Move this record into the **Original** list?")
        shown = df.loc[[row]].copy()
        shown.index = ["New original"]
    elif old == row:
        st.info("This record is already the original.")
        return
    else:
        st.write("Make this record the **original**? The current original will move to **Duplicates**.")
        shown = df.loc[[old, row]].copy()
        shown.index = ["Current original", "New original"]
    st.dataframe(shown)

    yes, no = st.columns(2)
    if yes.button("Yes, make original", type="primary"):
        split.promote(group_key, row)
        state.set_flash(f"Done: {_describe(df, split.cols, row)} is now the original.")
        st.rerun()
    if no.button("Cancel"):
        st.rerun()


def show_pending(df: pd.DataFrame) -> None:
    """Open the confirmation box if the user just clicked a "Make original" button."""
    pending = state.pop_pending()
    if pending:
        _confirm_dialog(df, *pending)
