"""Excel Duplicate Separator - entry point.   Run with:  streamlit run app.py"""
import streamlit as st

import config
from core.dedupe import build_split
from core.errors import DataError
from ui import options, results, state, upload

config.setup_logging()


def main() -> None:
    st.set_page_config(page_title=config.APP_TITLE, page_icon=config.APP_ICON, layout="wide")
    st.title(f"{config.APP_ICON} {config.APP_TITLE}")
    st.caption("Runs 100% on your computer. Your data never leaves this machine.")

    ds = upload.render_upload()
    if ds is None:
        st.info("Upload an Excel or CSV file to begin.")
        return

    st.success(f"Loaded {len(ds.df):,} records and {ds.df.shape[1]} columns "
               f"from {ds.filename} in {ds.load_seconds:.1f}s.")
    st.dataframe(ds.df.head(10))

    opts, submitted = options.render_options(ds.df)
    if submitted:
        try:
            with st.spinner("Finding duplicates…"):
                state.set_split(build_split(ds.df, opts.cols, opts.normalize, opts.keep_mode))
        except DataError as exc:
            st.error(str(exc))
            return

    split = state.get_split()
    if split is not None:
        results.render_results(ds, split)


main()
