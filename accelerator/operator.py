"""State update operator for the Common Good Accelerator."""


def require_value(state: dict) -> float:
    """Return ``state["value"]`` as a finite number in [0, 1], else raise ValueError.

    Shared by the operator, the demo anchor, and state loading so every
    consumer applies the same strict rule: a missing or malformed value fails
    loudly instead of silently defaulting to 0.0.
    """
    if "value" not in state:
        raise ValueError("State is missing 'value'")
    value = state["value"]
    # A closed interval rejects infinities and NaN. Exclude bool explicitly.
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError("State value must be a finite number in [0, 1]")
    return float(value)


def operator(state: dict, error_signal: float, learning_rate: float = 0.1) -> dict:
    """Apply proportional correction to the value and increment iteration."""
    value = require_value(state)
    next_state = dict(state)
    next_state["value"] = min(1.0, max(0.0, value + learning_rate * error_signal))
    next_state["iteration"] = int(next_state.get("iteration", 0)) + 1
    return next_state
