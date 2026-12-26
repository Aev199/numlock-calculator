import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.modules.setdefault("webview", types.SimpleNamespace(
    Window=object,
    create_window=lambda *args, **kwargs: object(),
    start=lambda *args, **kwargs: None,
))

import app
from history_rules import history_worthy, ordered_history


class HistoryRuleTests(unittest.TestCase):
    def test_only_expressions_are_candidates_for_recording(self):
        for text in ("1 500", "-2,5", "  ", "+2e-3", "−5"):
            self.assertFalse(history_worthy(text))
        self.assertTrue(history_worthy("1250*1.2"))

    def test_pins_survive_migration_and_do_not_consume_slots(self):
        items = [{"expression": str(i) + "+1", "id": str(i)} for i in range(505)]
        items[-1]["pinned"] = True
        items.append(dict(items[0], pinned=True))
        ordered = ordered_history(items, 500)
        self.assertEqual(len(ordered), 502)
        self.assertEqual([row["id"] for row in ordered[:2]], ["0", "504"])
        self.assertEqual(ordered[-1]["id"], "500")


class HistoryApiTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "data.json"
        self.api = app.AppApi(app.Storage(self.path))

    def expressions(self):
        return [item["expression"] for item in self.api.bootstrap()["history"]]

    def test_plain_number_updates_ans_across_restart_without_a_history_row(self):
        self.api.commit("2+2")
        self.api.commit("123")
        self.api = app.AppApi(app.Storage(self.path))
        self.assertEqual(self.api.preview("ans")["result"], "123")
        self.assertEqual(self.expressions(), ["2+2"])

    def test_enter_on_a_result_adds_nothing(self):
        self.assertIn("history_entry", self.api.commit("1250*1.2"))
        response = self.api.commit("1500")
        self.assertTrue(response["ok"])
        self.assertNotIn("history_entry", response)
        self.api.commit("1250*1.2")
        self.assertEqual(self.expressions(), ["1250*1.2"])

    def test_a_copied_calculation_is_remembered_without_side_effects(self):
        self.api.commit("2+2")
        self.assertIn("history_entry", self.api.remember_calculation("17*3"))
        self.assertEqual(self.expressions(), ["17*3", "2+2"])
        # ans still holds the last Enter, not the remembered value.
        self.assertEqual(self.api.preview("ans")["result"], "4")
        previous = self.api.bootstrap()["history"][0]
        updated = self.api.remember_calculation("17*3")["history_entry"]
        self.assertEqual(updated["id"], previous["id"])
        self.assertGreaterEqual(updated["created_at"], previous["created_at"])
        self.assertEqual(self.expressions(), ["17*3", "2+2"])
        self.assertNotIn("history_entry", self.api.remember_calculation("17*"))

    def test_assignments_are_never_remembered_implicitly(self):
        self.assertNotIn("history_entry", self.api.remember_calculation("span := 6"))
        self.assertNotIn("history_entry", self.api.remember_calculation("c(d) := pi*d^2/4"))
        self.assertEqual(self.expressions(), [])
        self.assertNotIn("span", self.api.bootstrap()["variables"])

    def test_repeat_moves_to_top_but_different_meanings_stay(self):
        first = self.api.commit("100+200")["history_entry"]
        self.api.commit("200+100")
        self.api.commit("100 + 200")
        rows = self.api.bootstrap()["history"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["id"], first["id"])
        self.api.commit("sin(30)")
        self.api.set_settings({"angle_mode": "RAD"})
        self.api.commit("sin(30)")
        self.assertEqual(self.expressions().count("sin(30)"), 2)
        for n in (2, 3):
            self.api.commit(f"span := {n}")
            self.api.commit("span*2")
        self.assertEqual(self.expressions().count("span*2"), 2)

    def test_pin_clear_restore_and_unpin(self):
        first = self.api.commit("8+1")["history_entry"]
        self.api.commit("3+1")
        self.api.pin_history(first["id"], True)
        self.api.commit("5+1")
        self.api.remember_calculation("8+1")
        rows = self.api.bootstrap()["history"]
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[0]["pinned"])
        self.api.clear_history()
        self.api = app.AppApi(app.Storage(self.path))
        self.assertEqual(self.expressions(), ["8+1"])
        self.api.restore_history(rows)
        self.assertEqual(self.expressions(), ["8+1", "5+1", "3+1"])
        self.api.pin_history(first["id"], False)
        self.api.clear_history()
        self.assertEqual(self.expressions(), [])

    def test_restored_result_is_distinct_from_identical_typed_input(self):
        self.api.save_draft("7 м", 1, True)
        self.assertTrue(app.AppApi(app.Storage(self.path)).bootstrap()["draft_is_result"])
        self.api.save_draft("7 м", 2)
        self.api.save_draft("7 м", 1, True)
        self.assertFalse(app.AppApi(app.Storage(self.path)).bootstrap()["draft_is_result"])

    def test_draft_is_separate_and_late_writes_cannot_overwrite_it(self):
        self.api.save_draft("1250+350+", 2)
        self.api.save_draft("1250", 1)
        restored = app.AppApi(app.Storage(self.path)).bootstrap()
        self.assertEqual(restored["calculator_draft"], "1250+350+")
        self.assertEqual(restored["history"], [])
        self.api.save_draft("", 3)
        self.assertEqual(app.AppApi(app.Storage(self.path)).bootstrap()["calculator_draft"], "")

    def test_clear_does_not_reimport_old_history_on_restart(self):
        store = app.Storage(self.path)
        store.set("nlcalc_history", '[{"expr":"1+1","res":"2"}]')
        migrated = app.AppApi(store)
        self.assertEqual(len(migrated.bootstrap()["history"]), 1)
        migrated.clear_history()
        self.assertEqual(app.AppApi(app.Storage(self.path)).bootstrap()["history"], [])

    def test_deleted_entries_come_back_in_order(self):
        for expression in ("1+1", "2+2", "3+3"):
            self.api.commit(expression)
        history = self.api.bootstrap()["history"]
        middle = history[1]
        self.api.delete_history(middle["id"])
        self.assertEqual(self.expressions(), ["3+3", "1+1"])
        self.api.restore_history([middle])
        self.assertEqual(self.expressions(), ["3+3", "2+2", "1+1"])
        self.api.restore_history([middle])
        self.assertEqual(len(self.expressions()), 3)

        self.api.clear_history()
        self.api.restore_history(history)
        self.assertEqual(self.expressions(), ["3+3", "2+2", "1+1"])
        reopened = app.AppApi(app.Storage(self.path))
        self.assertEqual([item["expression"] for item in reopened.bootstrap()["history"]], ["3+3", "2+2", "1+1"])



class HistoryRendererTests(unittest.TestCase):
    def test_renderer_records_inserts_and_undoes(self):
        import app_renderer

        html = app_renderer.render_document(Path(__file__).resolve().parents[1] / "renderer")
        for marker in (
            "remember_calculation",
            "restore_history",
            "insertHistoryResult",
            "historyDayLabel",
            "'Вернуть'",
            "__numcalcOnToggleHide",
            "pin_history",
            "save_draft",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertNotIn("Нажмите ещё раз, чтобы очистить историю", html)


if __name__ == "__main__":
    unittest.main()
