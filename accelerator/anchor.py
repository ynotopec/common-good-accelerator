"""Anchor functions for the Common Good Accelerator.

Per project.md the anchoring function f must be a hard external constraint
(data, oracle, rules) — never a self-evaluation. ``anchor_function`` below is
a placeholder kept for scaffolding and tests only; real deployments must
inject an external anchor such as ``external_file_anchor``.
"""

import json
from pathlib import Path


def anchor_function(state: dict) -> float:
    """PLACEHOLDER anchor: error = distance from 1.0 using the state's own score.

    Self-referential: the loop converges regardless of external reality.
    Replace with a real anchor (see ``external_file_anchor``) for production.
    """
    score = float(state.get("score", 0.0))
    bounded_score = min(1.0, max(0.0, score))
    return 1.0 - bounded_score


def external_file_anchor(path: Path):
    """Return an anchor that reads the measured score from an external file.

    The file is owned by an external process (oracle, data, rules) and must
    contain JSON of the form ``{"score": <float>}``. It fails loudly when the
    anchor signal is missing instead of falling back to self-evaluation.
    """
    path = Path(path)

    def anchor(state: dict) -> float:
        data = json.loads(path.read_text(encoding="utf-8"))
        score = float(data["score"])
        bounded_score = min(1.0, max(0.0, score))
        return 1.0 - bounded_score

    return anchor

