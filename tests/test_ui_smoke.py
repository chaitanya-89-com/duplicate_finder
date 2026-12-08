"""Smoke test of the UI modules against a fake `streamlit`, so it runs without Streamlit installed.

It checks that the screens run end to end on real data and that the button callbacks work.
It cannot judge how the page looks - run the real app for that.
"""
import contextlib
import importlib
import pathlib
import sys
import unittest
from unittest import mock

SAMPLE = pathlib.Path(__file__).resolve().parent.parent / "sample_data" / "employee_booth_allocation_test_data.xlsx"


class FakeSt:
    def __init__(self):
        self.session_state = {}
        self.calls = []
        self.press = set()          # labels of buttons that should read as "clicked"
        self.download_shown = False
        self.toasts = []

    # dialogs / reruns / messages
    def dialog(self, title, **kw):
        return lambda fn: fn

    def rerun(self):
        self.calls.append(("rerun",))

    def toast(self, message, **kw):
        self.toasts.append(message)

    # layout
    def columns(self, spec, **kw):
        n = spec if isinstance(spec, int) else len(spec)
        return [self] * n

    def tabs(self, labels):
        return [contextlib.nullcontext() for _ in labels]

    def expander(self, label, **kw):
        self.calls.append(("expander", label))
        return contextlib.nullcontext()

    def spinner(self, *a, **kw):
        return contextlib.nullcontext()

    # inputs
    def selectbox(self, label, options, index=0, **kw):
        return options[index]

    def radio(self, label, options, **kw):
        return options[0]

    def multiselect(self, label, options, default=None, **kw):
        return list(default or [])

    def number_input(self, label, value=1, **kw):
        return value

    def text_input(self, *a, **kw):
        return ""

    def button(self, label, on_click=None, args=(), **kw):
        if label in self.press:
            if on_click:
                on_click(*args)
            return True
        return False

    def download_button(self, *a, **kw):
        self.download_shown = True

    # output (ignored)
    def __getattr__(self, name):
        return lambda *a, **kw: None


class UiSmokeTests(unittest.TestCase):
    def setUp(self):
        self.st = FakeSt()
        patcher = mock.patch.dict(sys.modules, {"streamlit": self.st})
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in [m for m in sys.modules if m == "ui" or m.startswith("ui.")]:
            del sys.modules[name]
        self.state = importlib.import_module("ui.state")
        self.groups = importlib.import_module("ui.groups")
        self.confirm = importlib.import_module("ui.confirm")
        self.results = importlib.import_module("ui.results")

        from core.dedupe import build_split
        from core.io_utils import load_table
        t = load_table(SAMPLE.read_bytes(), SAMPLE.name, "Allocations")
        self.ds = self.state.Dataset("id", SAMPLE.name, t.sheets, t.sheet, t.df, 0.0)
        self.split = build_split(t.df, ["Empid"], True, "first")
        self.state.set_dataset(self.ds)
        self.state.set_split(self.split)

    def test_group_screen_draws_one_expander_per_group_on_page(self):
        self.groups.render_groups(self.ds.df, self.split)
        self.assertEqual(len([c for c in self.st.calls if c[0] == "expander"]), 10)

    def _first_dup(self):
        key = self.split.group_keys[0]
        return key, int(self.split.group_duplicates(key)[0]), self.split.group_original(key)

    def test_clicking_make_original_only_asks_for_confirmation(self):
        key, row, old = self._first_dup()
        self.state.request_promote(key, row)
        self.assertEqual(self.split.group_original(key), old)       # nothing changed yet
        self.assertEqual(self.state.pop_pending(), (key, row))
        self.assertIsNone(self.state.pop_pending())                 # cleared, never re-opens

    def test_button_in_group_screen_sets_pending(self):
        self.st.press.add("⬆ Make original")
        self.groups.render_groups(self.ds.df, self.split)
        self.assertIsNotNone(self.state.pop_pending())

    def test_yes_applies_swap_and_flashes_message(self):
        key, row, old = self._first_dup()
        self.state.request_promote(key, row)
        self.st.press.add("Yes, make original")
        self.confirm.show_pending(self.ds.df)
        self.assertEqual(self.split.group_original(key), row)
        self.assertIn(old, list(self.split.group_duplicates(key)))
        self.assertIn("now the original", self.state.pop_flash())

    def test_cancel_changes_nothing(self):
        key, row, old = self._first_dup()
        self.state.request_promote(key, row)
        self.st.press.add("Cancel")
        self.confirm.show_pending(self.ds.df)
        self.assertEqual(self.split.group_original(key), old)
        self.assertIsNone(self.state.pop_flash())

    def test_success_message_is_shown_as_toast_on_next_draw(self):
        self.state.set_flash("Done")
        self.results.render_results(self.ds, self.split)
        self.assertEqual(self.st.toasts, ["Done"])

    def test_download_is_built_only_on_request_and_invalidated_by_swaps(self):
        self.results._render_download(self.ds, self.split)
        self.assertIsNone(self.state.get_export())           # plain redraw builds nothing
        self.st.press.add("Prepare download")
        self.results._render_download(self.ds, self.split)
        self.st.press.clear()
        self.assertIsNotNone(self.state.get_export())
        self.assertTrue(self.st.download_shown)

        self.st.download_shown = False
        key = self.split.group_keys[0]
        self.split.promote(key, int(self.split.group_duplicates(key)[0]))
        self.results._render_download(self.ds, self.split)
        self.assertFalse(self.st.download_shown)             # stale file must not be offered

    def test_originals_tab_and_reset(self):
        self.results._render_originals(self.ds, self.split)
        key = self.split.group_keys[0]
        self.split.promote(key, int(self.split.group_duplicates(key)[0]))
        self.state.on_reset()
        self.assertEqual(self.split.group_original(key), self.split._init_orig_by_key[key])


if __name__ == "__main__":
    unittest.main()
