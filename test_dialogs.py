"""AppState must behave like app.py's own globals for dialogs.py."""
import unittest

from dialogs import AppState


class AppStateTest(unittest.TestCase):
    def test_reads_and_writes_the_shared_names(self):
        names = {"busy": False, "settings": ([], 1, None)}
        ui = AppState(names)
        self.assertFalse(ui.busy)
        ui.busy = True
        ui.settings = ([400], 1, 1000)
        self.assertEqual(names, {"busy": True, "settings": ([400], 1, 1000)})

    def test_sees_later_changes(self):
        names = {"games": None}
        ui = AppState(names)
        names["games"] = "session"
        self.assertEqual(ui.games, "session")

    def test_unknown_name(self):
        with self.assertRaises(AttributeError):
            AppState({}).missing


if __name__ == "__main__":
    unittest.main()
