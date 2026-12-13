"""Executable loop for the Common Good Accelerator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .anchor import MeasurementPending, anchor_function, external_file_anchor
from .operator import operator, require_value

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "STATE.json"
RUNLOG_FILE = BASE_DIR / "RUNLOG.md"


def load_state(path: Path = STATE_FILE) -> dict:
    if not path.exists():
        return {"value": 0.2, "iteration": 0}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict):
        raise ValueError("Expected a state JSON object")
    if "score" in state:
        state.setdefault("value", state.pop("score"))
    if type(state.get("iteration")) is not int or state["iteration"] < 0:
        raise ValueError("Invalid state iteration")
    # Validate (and normalize to float) the persisted value; legacy "score"
    # migrated above is checked by the same rule.
    state["value"] = require_value(state)
    return state


def save_state(state: dict, path: Path = STATE_FILE) -> None:
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def log(state: dict, error: float, result: dict, path: Path = RUNLOG_FILE) -> None:
    with path.open("a", encoding="utf-8") as file:
        file.write(
            f"Iteration {state['iteration']} | Error={error:.4f} "
            f"-> Iteration {result['iteration']} | Value={result['value']:.4f}\n"
        )


def step(
    state_path: Path = STATE_FILE,
    runlog_path: Path = RUNLOG_FILE,
    anchor=anchor_function,
) -> dict:
    return run(1, state_path, runlog_path, anchor)


def run(
    iterations: int,
    state_path: Path = STATE_FILE,
    runlog_path: Path = RUNLOG_FILE,
    anchor=anchor_function,
) -> dict:
    state = load_state(state_path)
    for _ in range(iterations):
        error = anchor(state)
        result = operator(state, error)
        save_state(result, state_path)
        log(state, error, result, runlog_path)
        state = result
    return state


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Common Good Accelerator loop")
    parser.add_argument("--iterations", type=int, default=50, help="Number of update steps")
    parser.add_argument(
        "--anchor-file",
        type=Path,
        default=None,
        help=(
            "JSON file owned by an external process, e.g. {\"iteration\": 0, \"score\": 0.7}. "
            "Without it the placeholder self-referential anchor is used."
        ),
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    anchor = (
        external_file_anchor(args.anchor_file) if args.anchor_file else anchor_function
    )
    try:
        final_state = run(args.iterations, anchor=anchor)
    except MeasurementPending as exc:
        print(exc, file=sys.stderr)
        final_state = load_state()
    except (OSError, ValueError) as exc:
        sys.exit(f"Cannot advance: {exc}")
    print(json.dumps(final_state, indent=2))
