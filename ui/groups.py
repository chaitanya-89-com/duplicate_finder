"""Duplicate Records tab: records grouped by the selected columns, with a button per record."""
from __future__ import annotations

import re

import pandas as pd
import streamlit as st

import config
from core.models import SplitState
from ui import state

_MD_SPECIAL = re.compile(r"([\\`*_\[\]$~<>])")


def _fmt(value) -> str:
    return "" if pd.isna(value) else str(value)


def _md_escape(text: str) -> str:
    return _MD_SPECIAL.sub(r"\\\1", text)


def render_groups(df: pd.DataFrame, split: SplitState) -> None:
    if split.n_groups == 0:
        st.info("No duplicate records were found for the selected column(s). "
                "Try fewer columns, or avoid columns that are unique per row.")
        return

    st.caption(
        "Records are grouped by the selected column(s). Click **⬆ Make original** on a record to move "
        "it into the Original list; the record that was the original of that group moves down to Duplicates."
    )

    f1, f2, f3 = st.columns([2, 1, 1])
    query = f1.text_input("Search groups", placeholder="type part of a value…").strip().lower()
    page_size = f2.selectbox("Groups per page", config.GROUPS_PER_PAGE_OPTIONS,
                             index=config.GROUPS_PER_PAGE_DEFAULT_INDEX)

    keys = [k for k in split.group_keys if query in k.lower()] if query else split.group_keys
    if not keys:
        st.warning("No group matches your search.")
        return

    pages = max(1, -(-len(keys) // page_size))
    page = f3.number_input("Page", min_value=1, max_value=pages, value=1, step=1)
    st.caption(f"{len(keys):,} group(s) · page {page} of {pages}")

    all_cols = list(df.columns)
    chosen = st.multiselect("Columns to display", all_cols,
                            default=all_cols[:config.GROUP_VIEW_MAX_DEFAULT_COLUMNS])
    view_cols = chosen or all_cols[:1]
    widths = [1.4] + [1] * len(view_cols)

    for key in keys[(page - 1) * page_size: page * page_size]:
        members = split.members[key]
        original = split.group_original(key)
        dups = split.group_duplicates(key)

        title = config.KEY_SEPARATOR.join(_fmt(df.at[members[0], c]) for c in split.cols)
        with st.expander(f"{_md_escape(title)}  —  {len(dups)} duplicate(s)", expanded=True):
            header = st.columns(widths)
            header[0].markdown("**Action**")
            for cell, name in zip(header[1:], view_cols):
                cell.markdown(f"**{_md_escape(str(name))}**")

            if original is not None:   # shown first so the user can compare
                row = st.columns(widths)
                row[0].markdown("✅ **Original**")
                for cell, value in zip(row[1:], df.loc[original, view_cols]):
                    cell.text(_fmt(value))

            for r in dups:
                r = int(r)
                row = st.columns(widths)
                row[0].button("⬆ Make original", key=f"promote_{r}",
                              on_click=state.request_promote, args=(key, r))
                for cell, value in zip(row[1:], df.loc[r, view_cols]):
                    cell.text(_fmt(value))
