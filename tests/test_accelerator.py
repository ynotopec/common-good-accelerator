import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from accelerator.anchor import MeasurementPending, anchor_function, external_file_anchor
from accelerator.main import load_state, run, save_state, step
from accelerator.operator import operator


class AcceleratorTests(unittest.TestCase):
    def test_anchor_bounds_value(self):
        self.assertEqual(anchor_function({"value": 1.5}), 0.0)
        self.assertEqual(anchor_function({"value": -1}), 1.0)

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


    def test_save_state_is_atomic_and_leaves_no_temp_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "STATE.json"
            save_state({"value": 0.5, "iteration": 1}, state_path)
            self.assertEqual(json.loads(state_path.read_text()), {"value": 0.5, "iteration": 1})
            self.assertEqual(list(Path(tmpdir).iterdir()), [state_path])

    def test_failed_serialization_preserves_previous_state(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "STATE.json"
            save_state({"value": 0.5, "iteration": 1}, state_path)
            with self.assertRaises(TypeError):
                save_state({"value": object(), "iteration": 2}, state_path)
            # The previous state survives intact; no temp file is left behind.
            self.assertEqual(json.loads(state_path.read_text()), {"value": 0.5, "iteration": 1})
            self.assertEqual([p.name for p in Path(tmpdir).iterdir()], ["STATE.json"])

    def test_mid_write_failure_preserves_state(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "STATE.json"
            save_state({"value": 0.5, "iteration": 1}, state_path)
            before = state_path.read_bytes()

            def partial_write(self, data, **kwargs):
                # Simulate a crash mid-write: half the bytes land, then failure.
                with open(self, "w", encoding=kwargs.get("encoding", "utf-8")) as handle:
                    handle.write(str(data)[: len(str(data)) // 2])
                raise OSError("simulated mid-write failure")

            with mock.patch.object(Path, "write_text", partial_write):
                with self.assertRaises(OSError):
                    save_state({"value": 0.9, "iteration": 2}, state_path)

            # The failed write hit the temp file; STATE.json is untouched and
            # still loads. A direct-write implementation would corrupt it here.
            self.assertEqual(state_path.read_bytes(), before)
            self.assertEqual(load_state(state_path)["iteration"], 1)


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

    def test_worse_measurement_overrides_rising_value(self):
        for iteration, score in enumerate((0.8, 0.3)):
            evidence = json.dumps({"iteration": iteration, "score": score}).encode()
            self.oracle.write_bytes(evidence)
            before = load_state(self.state)["value"]
            step(*self.args)
            self.assertEqual(self.oracle.read_bytes(), evidence)
            persisted = json.loads(self.state.read_bytes())
            self.assertNotIn("score", persisted)
            self.assertAlmostEqual(persisted["value"], before + 0.1 * (1 - score))
            self.assertIn(f"Iteration {iteration} | Error={1 - score:.4f}", self.log.read_text())

    def test_lost_oracle_never_falls_back_to_demo(self):
        self.oracle.write_text('{"iteration": 0, "score": 0.4}')
        step(*self.args)
        before = self.state.read_bytes(), self.log.read_bytes()
        self.oracle.unlink()
        with self.assertRaises(FileNotFoundError):
            run(3, *self.args)
        self.assertEqual(before, (self.state.read_bytes(), self.log.read_bytes()))
        self.assertFalse(self.oracle.exists())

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


if __name__ == "__main__":
    unittest.main()
