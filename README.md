# Excel Duplicate Separator

Local web app (Streamlit) that splits an Excel/CSV table into **Original** and **Duplicate** records
based on the columns you choose, lets you swap which record is the original, and exports the result.
Everything runs on your own computer.

## Run

```
pip install -r requirements.txt
streamlit run app.py
```
Opens at http://localhost:8501. Try it with the files in `sample_data/`.

## Project layout

```
app.py              entry point (wires the screens together)
config.py           all settings: limits, page sizes, separators
core/               business logic, no Streamlit imports (easy to test)
  dedupe.py         key building + the First / Last / Remove-all split
  models.py         SplitState: row numbers only, O(1) swap (promote) and reset
  io_utils.py       read xlsx/xls/csv once; export xlsx or csv-zip
  errors.py         DataError = messages that are safe to show the user
ui/                 Streamlit screens
  upload.py         step 1, parses the file once and keeps it in session state
  options.py        steps 2-4, columns / rule / submit
  results.py        counts, "Prepare download", Original tab
  groups.py         Duplicate tab, grouped, with the "Make original" buttons
  confirm.py        confirmation box shown before a swap is applied
  state.py          the only module that touches st.session_state
tests/              unit tests + a large-file benchmark
sample_data/        test workbooks
```

## How it stays fast on lakhs of rows

| Problem | What the app does |
|---|---|
| File re-read on every click | Parsed once per upload/sheet, kept in session state, never copied |
| Download built on every refresh | Built only when you click **Prepare download**; marked stale after any swap |
| Swap touches the whole table | The state holds row numbers only; a swap flips two flags (O(1)) |
| Browser flooded with rows | Original tab and Duplicate groups are paginated; only one page is sent |
| Slow Excel export | `xlsxwriter` engine; CSV (zip) option is faster still |
| Slow Excel reading | Uses `python-calamine` automatically when installed |

Measured on a 100,000-row file (sandbox machine, `python -m tests.benchmark`): load 4 s, find duplicates 0.1 s,
1,000 swaps under 0.01 s, CSV export 0.3 s, Excel export 4.6 s.

## Behaviour notes

* A record is a duplicate only if **all** selected columns match (AND).
* Rows where every selected cell is blank are never treated as duplicates; they stay in Original and are counted on screen.
* **Make original** asks for confirmation first (shows the current and the new original side by side), then shows a success message.
* "Remove all duplicates": no copy stays original. Pressing **Make original** on one record then adds it to Original.
* Excel cell text is written as-is (text like `=1+1` or a URL is not turned into a formula or link).
* Excel allows 1,048,575 data rows per sheet; for bigger results use the CSV export.

## Tests

```
python -m unittest discover -s tests -t .
python -m tests.benchmark 100000
```
