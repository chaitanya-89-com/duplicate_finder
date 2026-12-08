"""Central place for every tunable setting of the application."""
import logging

APP_TITLE = "Excel Duplicate Separator"
APP_ICON = "📊"

# --- files ---------------------------------------------------------------
SUPPORTED_EXTENSIONS = ["xlsx", "xlsm", "xls", "csv"]
MAX_FILE_MB = 500                  # keep in sync with .streamlit/config.toml
EXCEL_MAX_ROWS = 1_048_575         # Excel sheet limit (1 header row used)

# --- logic ---------------------------------------------------------------
KEY_SEPARATOR = " | "              # joins the selected column values into one key

# --- UI ------------------------------------------------------------------
GROUPS_PER_PAGE_OPTIONS = [5, 10, 25, 50]
GROUPS_PER_PAGE_DEFAULT_INDEX = 1  # -> 10
ORIGINALS_PER_PAGE_OPTIONS = [100, 500, 1000]
ORIGINALS_PER_PAGE_DEFAULT_INDEX = 1
GROUP_VIEW_MAX_DEFAULT_COLUMNS = 8 # columns shown by default inside a group


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
