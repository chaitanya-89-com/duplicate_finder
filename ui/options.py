"""Steps 2-4: choose columns, choose the rule, submit."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from core.dedupe import KeepMode

KEEP_LABELS = {
    "i) First occurrence as original": KeepMode.FIRST,
    "ii) Last occurrence as original": KeepMode.LAST,
    "iii) Remove all duplicates (no copy kept as original)": KeepMode.NONE,
}


@dataclass(frozen=True)
class Options:
    cols: list[str]
    keep_mode: KeepMode
    normalize: bool


def render_options(df: pd.DataFrame) -> tuple[Options, bool]:
    """Draw the controls. Returns (options, submit_clicked)."""
    cols = st.multiselect(
        "2. Select the column(s) to check duplicates on",
        list(df.columns),
        help="A record is a duplicate only when ALL selected columns match another record. "
             "Do not pick a column that is unique for every row (like a serial number).",
    )

    c1, c2 = st.columns(2)
    with c1:
        label = st.radio("3. Which copy counts as the original?", list(KEEP_LABELS))
    with c2:
        normalize = st.checkbox(
            "Ignore upper/lower case and extra spaces", value=True,
            help='Treats "Rahul " and "rahul" as the same value.',
        )

    clicked = st.button("Submit", type="primary", disabled=not cols)
    if not cols:
        st.info("Select at least one column to enable the Submit button.")

    return Options(cols, KEEP_LABELS[label], normalize), clicked
