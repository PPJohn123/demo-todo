"""Run with python -m unittest -v test_persistence."""
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


DEFAULTS = [("Buy milk", False), ("Wash dishes", False), ("Write a novel", False)]


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.script = Path(shutil.copy(Path(__file__).with_name("streamlit_app.py"), folder.name))
        self.data = self.script.with_name("todos.json")

    def reopen(self):
        app = AppTest.from_file(str(self.script), default_timeout=30).run()
        self.assertFalse(app.exception)
        return app

    def assert_items(self, app, expected):
        self.assertFalse(app.exception)
        self.assertEqual([(box.label, box.value) for box in app.checkbox], expected)

    def click(self, app, label):
        next(button for button in app.button if button.label == label).click().run()

    def assert_stats(self, app, total, completed, remaining):
        self.assertFalse(app.exception)
        self.assertEqual(
            [(metric.label, metric.value) for metric in app.metric],
            [("Total", str(total)), ("Completed", str(completed)),
             ("Remaining", str(remaining))],
        )

    def saved_ids(self):
        return [row["uid"] for row in json.loads(self.data.read_text(encoding="utf-8"))]

    def test_missing_file_creates_and_saves_defaults(self):
        self.assertFalse(self.data.exists())
        self.assert_items(self.reopen(), DEFAULTS)
        saved = self.data.read_bytes()
        self.assert_items(self.reopen(), DEFAULTS)
        self.assertEqual(self.data.read_bytes(), saved)

    def test_edits_survive_new_sessions(self):
        app = self.reopen()
        app.text_input[0].input("买牛奶")
        self.click(app, "Add")
        app = self.reopen()
        self.assert_items(app, DEFAULTS + [("买牛奶", False)])
        app.checkbox[-1].check().run()
        app = self.reopen()
        self.assert_items(app, DEFAULTS + [("买牛奶", True)])
        app.checkbox[-1].uncheck().run()
        app = self.reopen()
        self.assert_items(app, DEFAULTS + [("买牛奶", False)])
        app.button(key="delete_1").click().run()
        self.assert_items(self.reopen(), [DEFAULTS[0], DEFAULTS[2], ("买牛奶", False)])

    def test_bulk_delete_and_empty_list_survive_reload(self):
        app = self.reopen()
        app.checkbox[0].check().run()
        app.checkbox[2].check().run()
        self.click(app, ":small[Delete all checked]")
        app = self.reopen()
        self.assert_items(app, [DEFAULTS[1]])
        app.checkbox[0].check().run()
        self.click(app, ":small[Delete all checked]")
        self.assert_items(self.reopen(), [])

    def test_consecutive_edits_in_one_session_survive_reload(self):
        app = self.reopen()
        for text in ("first", "second"):
            app.text_input[0].input(text)
            self.click(app, "Add")
        app.checkbox[3].check().run()
        app.button(key="delete_1").click().run()
        expected = [DEFAULTS[0], DEFAULTS[2], ("first", True), ("second", False)]
        self.assert_items(app, expected)
        self.assert_items(self.reopen(), expected)

    def test_toggles_after_deleting_an_earlier_item_hit_the_right_task(self):
        app = self.reopen()
        app.checkbox[1].check().run()
        app.button(key="delete_0").click().run()
        self.assert_items(app, [("Wash dishes", True), ("Write a novel", False)])
        app.checkbox[1].check().run()
        app.checkbox[0].uncheck().run()
        expected = [("Wash dishes", False), ("Write a novel", True)]
        self.assert_items(app, expected)
        self.assert_items(self.reopen(), expected)

    def test_same_named_tasks_are_checked_and_deleted_independently(self):
        self.data.write_text("[]", encoding="utf-8")
        app = self.reopen()
        for _ in range(2):
            app.text_input[0].input("same")
            self.click(app, "Add")
        first, second = self.saved_ids()
        self.assertNotEqual(first, second)
        app.checkbox[1].check().run()
        self.assert_items(app, [("same", False), ("same", True)])
        app = self.reopen()
        self.assert_items(app, [("same", False), ("same", True)])
        app.button(key="delete_0").click().run()
        self.assert_items(app, [("same", True)])
        self.assertEqual(self.saved_ids(), [second])
        self.assert_items(self.reopen(), [("same", True)])

    def test_ids_are_stable_across_reload_and_toggle(self):
        self.reopen()
        ids = self.saved_ids()
        keys = [f"todo-chk-{uid}" for uid in ids]
        app = self.reopen()
        self.assertEqual([box.key for box in app.checkbox], keys)
        app.checkbox[1].check().run()
        self.assertEqual(self.saved_ids(), ids)
        app = self.reopen()
        self.assertEqual([box.key for box in app.checkbox], keys)
        app.checkbox[1].uncheck().run()
        self.assertEqual(self.saved_ids(), ids)

    def test_adding_to_a_reloaded_empty_list_does_not_restore_defaults(self):
        self.data.write_text("[]", encoding="utf-8")
        app = self.reopen()
        self.assert_items(app, [])
        app.text_input[0].input("fresh start")
        self.click(app, "Add")
        self.assert_items(app, [("fresh start", False)])
        self.assert_items(self.reopen(), [("fresh start", False)])

    def test_stats_count_the_default_list(self):
        self.assert_stats(self.reopen(), 3, 0, 3)

    def test_stats_follow_adding_and_toggling(self):
        app = self.reopen()
        app.text_input[0].input("new task")
        self.click(app, "Add")
        self.assert_stats(app, 4, 0, 4)
        app.checkbox[0].check().run()
        self.assert_stats(app, 4, 1, 3)
        app.checkbox[3].check().run()
        self.assert_stats(app, 4, 2, 2)
        app.checkbox[0].uncheck().run()
        self.assert_stats(app, 4, 1, 3)

    def test_stats_follow_deleting_and_clearing(self):
        app = self.reopen()
        app.checkbox[0].check().run()
        app.checkbox[1].check().run()
        self.assert_stats(app, 3, 2, 1)
        app.button(key="delete_0").click().run()
        self.assert_stats(app, 2, 1, 1)
        app.button(key="delete_1").click().run()
        self.assert_stats(app, 1, 1, 0)
        self.click(app, ":small[Delete all checked]")
        self.assert_items(app, [])
        self.assert_stats(app, 0, 0, 0)
        self.assert_stats(self.reopen(), 0, 0, 0)

    def test_stats_match_the_task_list_after_reload(self):
        app = self.reopen()
        app.text_input[0].input("new task")
        self.click(app, "Add")
        app.checkbox[1].check().run()
        app.button(key="delete_0").click().run()
        app = self.reopen()
        self.assert_items(app, [("Wash dishes", True), ("Write a novel", False),
                                ("new task", False)])
        self.assert_stats(app, 3, 1, 2)

    def test_damaged_file_displays_recovery_steps_and_is_preserved(self):
        row = {"text": "task", "uid": "id", "is_done": False}
        cases = [b"{", b"\xff", b"{}", b"[{}]"]
        cases.append(json.dumps([row, {**row, "text": "another task"}]).encode())
        cases.append(json.dumps([{**row, "unexpected": True}]).encode())
        for key, value in (("text", 123), ("uid", None), ("is_done", "false")):
            cases.append(json.dumps([{**row, key: value}]).encode())
        for data in cases:
            with self.subTest(data=data):
                self.data.write_bytes(data)
                app = self.reopen()
                self.assertEqual(len(app.error), 1)
                for detail in (str(self.data), "Back up", "Repair", "move it"):
                    self.assertIn(detail, app.error[0].value)
                self.assertFalse(app.button)
                self.assertEqual(self.data.read_bytes(), data)

    def test_unreadable_file_reports_permissions_and_preserves_contents(self):
        self.reopen()
        saved = self.data.read_bytes()
        mode = self.data.stat().st_mode & 0o777
        self.data.chmod(0)
        try:
            try:
                self.data.read_bytes()
            except PermissionError:
                pass
            else:
                self.skipTest("Current account can read a file with mode 000")
            app = self.reopen()
            self.assertEqual(len(app.error), 1)
            self.assertIn(str(self.data), app.error[0].value)
            self.assertIn("permissions", app.error[0].value)
            self.assertFalse(app.button)
        finally:
            self.data.chmod(mode)
        self.assertEqual(self.data.read_bytes(), saved)

    def test_failed_replace_cleans_up_the_temporary_file(self):
        app = self.reopen()
        saved = self.data.read_bytes()
        observed = []

        def deny_replace(source, target):
            self.assertTrue(target.samefile(self.data))
            self.assertTrue(source.is_file())
            observed.append(source)
            raise PermissionError("replace denied")

        with patch.object(Path, "replace", deny_replace):
            app.text_input[0].input("retry later")
            self.click(app, "Add")
        self.assertFalse(app.exception)
        self.assertIn("replace denied", app.error[0].value)
        self.assertEqual(len(observed), 1)
        self.assertFalse(observed[0].exists())
        self.assertEqual(self.data.read_bytes(), saved)

    def test_failed_writes_preserve_disk_widgets_and_submitted_input(self):
        app = self.reopen()
        app.checkbox[0].check().run()
        expected = [("Buy milk", True), *DEFAULTS[1:]]
        saved = self.data.read_bytes()
        with patch.object(Path, "replace", side_effect=PermissionError("write denied")):
            app.text_input[0].input("保留这段输入")
            self.click(app, "Add")
            self.assertEqual(app.text_input[0].value, "保留这段输入")
            self.assert_items(app, expected)
            self.assertIn("write denied", app.error[0].value)
            for action in (lambda: app.checkbox[0].uncheck().run(),
                           lambda: app.button(key="delete_1").click().run(),
                           lambda: self.click(app, ":small[Delete all checked]")):
                action()
                self.assert_items(app, expected)
                self.assertIn("write denied", app.error[0].value)
                self.assertEqual(self.data.read_bytes(), saved)
        self.assert_items(self.reopen(), expected)
        self.click(app, "Add")
        self.assert_items(self.reopen(), expected + [("保留这段输入", False)])
