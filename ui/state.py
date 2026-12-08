"""Thin wrapper around st.session_state so the rest of the UI never touches raw keys."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from core.io_utils import ExportFile
from core.models import SplitState

_DATASET, _SPLIT, _EXPORT, _FAILED = "dataset", "split", "export", "failed_upload"
_PENDING, _FLASH = "pending_promote", "flash_message"


@dataclass
class Dataset:
    file_id: object
    filename: str
    sheets: list[str]
    sheet: str | None
    df: pd.DataFrame          # read ONCE per file/sheet, never mutated
    load_seconds: float


@dataclass
class PreparedExport:
    version: int              # SplitState.version it was built from
    fmt: str
    file: ExportFile


# ---- dataset
def get_dataset() -> Dataset | None:
    return st.session_state.get(_DATASET)


def set_dataset(ds: Dataset) -> None:
    """A new file or sheet invalidates the previous result and export."""
    st.session_state[_DATASET] = ds
    st.session_state.pop(_SPLIT, None)
    st.session_state.pop(_EXPORT, None)


def clear_all() -> None:
    for k in (_DATASET, _SPLIT, _EXPORT, _FAILED, _PENDING, _FLASH):
        st.session_state.pop(k, None)


def get_failed() -> tuple[object, str] | None:
    return st.session_state.get(_FAILED)


def set_failed(file_id: object, message: str) -> None:
    st.session_state[_FAILED] = (file_id, message)


# ---- split result
def get_split() -> SplitState | None:
    return st.session_state.get(_SPLIT)


def set_split(split: SplitState) -> None:
    st.session_state[_SPLIT] = split
    st.session_state.pop(_EXPORT, None)


# ---- prepared download
def get_export() -> PreparedExport | None:
    return st.session_state.get(_EXPORT)


def set_export(export: PreparedExport) -> None:
    st.session_state[_EXPORT] = export


# ---- confirmation flow for "Make original"
def request_promote(group_key: str, row: int) -> None:
    """Button callback: remember the click; the confirmation box asks before anything changes."""
    st.session_state[_PENDING] = (group_key, int(row))


def pop_pending() -> tuple[str, int] | None:
    """Read and clear the pending request (so a dismissed box never re-opens by itself)."""
    return st.session_state.pop(_PENDING, None)


def set_flash(message: str) -> None:
    st.session_state[_FLASH] = message


def pop_flash() -> str | None:
    return st.session_state.pop(_FLASH, None)


def on_reset() -> None:
    split = get_split()
    if split is not None:
        split.reset()
