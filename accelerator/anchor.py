"""Demo and external anchors for the Common Good Accelerator."""

import json
from pathlib import Path


class MeasurementPending(Exception):
    """The oracle still reports a previous iteration."""


def anchor_function(state: dict) -> float:
    """Demo only. Derive error from the optimizer's own value."""
    value = float(state["value"])
    return 1.0 - min(1.0, max(0.0, value))


def external_file_anchor(path: Path):
    """Read one external measurement for the current iteration."""
    path = Path(path)

    def anchor(state: dict) -> float:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected an oracle JSON object")
        iteration = data.get("iteration")
        if type(iteration) is not int or iteration < 0:
            raise ValueError("Oracle iteration must be a non-negative integer")
        score = data.get("score")
        # A closed interval rejects infinities and NaN. Exclude bool explicitly.
        if type(score) not in (int, float) or not 0 <= score <= 1:
            raise ValueError("Oracle score must be a finite number in [0, 1]")
        if iteration < state["iteration"]:
            raise MeasurementPending(f"Awaiting oracle iteration {state['iteration']}")
        if iteration > state["iteration"]:
            raise ValueError("Oracle iteration is ahead of the current state")
        return 1.0 - score

    return anchor
