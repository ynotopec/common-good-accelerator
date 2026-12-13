import tempfile
import unittest
from pathlib import Path

from accelerator.anchor import anchor_function, external_file_anchor
from accelerator.main import load_state, run, save_state
from accelerator.operator import operator


class AcceleratorTests(unittest.TestCase):
    def test_anchor_bounds_score(self):
        self.assertEqual(anchor_function({"score": 1.5}), 0.0)
        self.assertEqual(anchor_function({"score": -1}), 1.0)

    def test_operator_increments_iteration_and_improves_score(self):
        state = {"score": 0.2, "iteration": 0}
        next_state = operator(state, 0.8)
        self.assertEqual(next_state["iteration"], 1)
        self.assertGreater(next_state["score"], state["score"])

    def test_load_save_and_run_with_temp_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "STATE.json"
            runlog_path = Path(tmpdir) / "RUNLOG.md"
            save_state({"score": 0.0, "iteration": 0}, state_path)

            initial = load_state(state_path)
            self.assertEqual(initial["iteration"], 0)

            final_state = run(5, state_path=state_path, runlog_path=runlog_path)
            self.assertEqual(final_state["iteration"], 5)
            self.assertGreater(final_state["score"], 0.0)
            self.assertTrue(runlog_path.exists())

    def test_repeated_updates_converge(self):
        state = {"score": 0.2, "iteration": 0}
        for _ in range(10):
            state = operator(state, anchor_function(state))
        self.assertGreater(state["score"], 0.6)

    def test_external_file_anchor_reads_external_signal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            anchor_path = Path(tmpdir) / "oracle.json"
            anchor_path.write_text('{"score": 0.7}', encoding="utf-8")
            anchor = external_file_anchor(anchor_path)
            # The anchor reflects the external signal, not the state's score.
            self.assertAlmostEqual(anchor({"score": 0.0}), 0.3)
            self.assertAlmostEqual(anchor({"score": 1.0}), 0.3)

    def test_external_file_anchor_fails_loudly_when_signal_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            anchor = external_file_anchor(Path(tmpdir) / "missing.json")
            with self.assertRaises(FileNotFoundError):
                anchor({"score": 0.0})

    def test_run_uses_injected_anchor(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "STATE.json"
            runlog_path = Path(tmpdir) / "RUNLOG.md"
            save_state({"score": 0.0, "iteration": 0}, state_path)
            run(3, state_path=state_path, runlog_path=runlog_path, anchor=lambda state: 0.5)
            self.assertIn("Error=0.5000", runlog_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
