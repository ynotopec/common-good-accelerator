import json
import tempfile
import unittest
from pathlib import Path

from accelerator.anchor import MeasurementPending, anchor_function, external_file_anchor
from accelerator.main import load_state, run, save_state, step
from accelerator.operator import operator


class AcceleratorTests(unittest.TestCase):
    def test_anchor_bounds_value(self):
        self.assertAlmostEqual(anchor_function({"value": 0.3}), 0.7)
        self.assertEqual(anchor_function({"value": 0}), 1.0)
        self.assertEqual(anchor_function({"value": 1}), 0.0)
        for bad in (1.5, -1, "0.3", True, None, float("nan")):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    anchor_function({"value": bad})

    def test_operator_requires_valid_value(self):
        with self.assertRaises(ValueError):
            operator({"iteration": 0}, 0.5)
        with self.assertRaises(ValueError):
            operator({"value": 1.5, "iteration": 0}, 0.5)

    def test_load_state_rejects_invalid_state(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "STATE.json"
            for bad in (
                {"iteration": 3},
                {"value": "0.5", "iteration": 3},
                {"value": 1.5, "iteration": 3},
                {"value": True, "iteration": 3},
                [1, 2],
            ):
                path.write_text(json.dumps(bad))
                with self.subTest(state=bad):
                    with self.assertRaises(ValueError):
                        load_state(path)

    def test_legacy_score_is_validated_during_migration(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "STATE.json"
            path.write_text('{"iteration": 1, "score": 1.5}')
            with self.assertRaises(ValueError):
                load_state(path)
            path.write_text('{"iteration": 1, "score": 0.5}')
            self.assertEqual(load_state(path), {"value": 0.5, "iteration": 1})

    def test_operator_increments_iteration_and_improves_value(self):
        state = {"value": 0.2, "iteration": 0}
        next_state = operator(state, 0.8)
        self.assertEqual(next_state["iteration"], 1)
        self.assertGreater(next_state["value"], state["value"])

    def test_load_save_and_run_with_temp_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "STATE.json"
            runlog_path = Path(tmpdir) / "RUNLOG.md"
            save_state({"value": 0.0, "iteration": 0}, state_path)

            initial = load_state(state_path)
            self.assertEqual(initial["iteration"], 0)

            final_state = run(5, state_path=state_path, runlog_path=runlog_path)
            self.assertEqual(final_state["iteration"], 5)
            self.assertGreater(final_state["value"], 0.0)
            self.assertTrue(runlog_path.exists())

    def test_repeated_updates_converge(self):
        state = {"value": 0.2, "iteration": 0}
        for _ in range(10):
            state = operator(state, anchor_function(state))
        self.assertGreater(state["value"], 0.6)

    def test_external_file_anchor_reads_external_signal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            anchor_path = Path(tmpdir) / "oracle.json"
            anchor_path.write_text('{"iteration": 0, "score": 0.7}', encoding="utf-8")
            anchor = external_file_anchor(anchor_path)
            # The anchor reflects the external signal, not the state's value.
            self.assertAlmostEqual(anchor({"iteration": 0, "value": 0.0}), 0.3)
            self.assertAlmostEqual(anchor({"iteration": 0, "value": 1.0}), 0.3)

    def test_external_file_anchor_fails_loudly_when_signal_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            anchor = external_file_anchor(Path(tmpdir) / "missing.json")
            with self.assertRaises(FileNotFoundError):
                anchor({"iteration": 0, "value": 0.0})

    def test_run_uses_injected_anchor(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "STATE.json"
            runlog_path = Path(tmpdir) / "RUNLOG.md"
            save_state({"value": 0.0, "iteration": 0}, state_path)
            run(3, state_path=state_path, runlog_path=runlog_path, anchor=lambda state: 0.5)
            self.assertIn("Error=0.5000", runlog_path.read_text(encoding="utf-8"))


class OracleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.oracle = Path(tmp.name) / "oracle.json"
        self.state = Path(tmp.name) / "STATE.json"
        self.log = Path(tmp.name) / "RUNLOG.md"
        self.args = (self.state, self.log, external_file_anchor(self.oracle))

    def test_suspend_and_resume_across_calls(self):
        self.oracle.write_text('{"iteration": 0, "score": 0.7}')
        with self.assertRaises(MeasurementPending):
            run(20, *self.args)
        self.assertAlmostEqual(load_state(self.state)["value"], 0.23)
        before = self.state.read_bytes(), self.log.read_bytes()
        with self.assertRaises(MeasurementPending):
            step(*self.args)
        self.assertEqual(before, (self.state.read_bytes(), self.log.read_bytes()))
        self.oracle.write_text('{"iteration": 1, "score": 0.7}')
        result = step(*self.args)
        self.assertEqual(result["iteration"], 2)
        self.assertAlmostEqual(result["value"], 0.26)
        self.assertNotIn("score", result)

    def test_invalid_signal_never_commits(self):
        invalid = [{"iteration": 0, "score": x} for x in (
            True, False, None, "0.7", -0.1, 1.1, float("nan"), float("inf"),
        )]
        invalid.extend({"iteration": x, "score": 0} for x in (False, 0.0, -1, 1))
        invalid.extend([{}, {"score": 0.7}, {"iteration": 0}, []])
        for data in invalid:
            with self.subTest(data=data):
                self.oracle.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    step(*self.args)
                self.assertFalse(self.state.exists())
                self.assertFalse(self.log.exists())

    def test_legacy_state_migrates_on_success(self):
        save_state({"iteration": 12, "score": 0.85}, self.state)
        self.oracle.write_text('{"iteration": 12, "score": 1}')
        step(*self.args)
        self.assertEqual(json.loads(self.state.read_text()), {"iteration": 13, "value": 0.85})

    def test_saturated_value_does_not_imply_zero_error(self):
        save_state({"iteration": 2, "value": 1.0}, self.state)
        self.oracle.write_text('{"iteration": 2, "score": 0}')
        step(*self.args)
        self.assertIn("Iteration 2 | Error=1.0000", self.log.read_text())

    def test_corrupt_state_without_value_never_commits(self):
        # Regression: a state file missing "value" used to silently default
        # to 0.0 in external mode (and raise a raw KeyError in demo mode).
        self.state.write_text('{"iteration": 3}')
        self.oracle.write_text('{"iteration": 3, "score": 0.5}')
        with self.assertRaises(ValueError):
            run(5, *self.args)
        self.assertFalse(self.log.exists())
        self.assertEqual(json.loads(self.state.read_text()), {"iteration": 3})


if __name__ == "__main__":
    unittest.main()
