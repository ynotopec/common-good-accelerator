## Minimal Architecture – Common Good Accelerator

This repository now includes a runnable reference implementation of the minimal accelerator loop described in `project.md`.

## Repository structure

```text
.
├── accelerator/
│   ├── __init__.py
│   ├── anchor.py
│   ├── operator.py
│   └── main.py
├── tests/
│   └── test_accelerator.py
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── project.md
└── README.md
```

`STATE.json` and `RUNLOG.md` are runtime artifacts generated inside
`accelerator/` on every run; they are gitignored, not tracked.

## Quick start

Run the optimizer loop:

```bash
python -m accelerator.main --iterations 20
```

Run with an external anchor — a JSON file owned by an external process
(oracle, data, rules), as required by `project.md`:

```bash
echo '{"score": 0.7}' > /tmp/oracle.json
python -m accelerator.main --iterations 20 --anchor-file /tmp/oracle.json
```

Run tests:

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

---

# 1️⃣ Minimal instantiation of components

| Element                   | Minimal implementation             | Role                   |
| ------------------------- | ---------------------------------- | ---------------------- |
| **State (S)**             | Persistent `STATE.json`            | System memory          |
| **Anchoring function (f)**| Pure, verifiable external function | Objective measurement  |
| **Operator (π)**          | Deterministic algorithm            | Proposes a correction  |
| **Log**                   | `RUNLOG.md`                        | Traceability           |

---

# 2️⃣ Concrete implementation summary

* `anchor_function(state)` is a **placeholder** anchor: it computes the error as `1.0 - score` from the state's own score. Self-referential — it converges regardless of external reality. Scaffolding and tests only.
* `external_file_anchor(path)` returns an anchor that reads the measured score from a JSON file owned by an external process (`{"score": <float>}`). Missing signal → fails loudly, no silent fallback to self-evaluation.
* `run(iterations, anchor=...)` consumes an **injected** anchor function; the default is the placeholder.
* `operator(state, error)` applies a proportional correction and increments iteration.

Formal recurrence:

[
S_{t+1} = \pi(S_t, f(S_t))
]

---

# 3️⃣ Security invariant

* `anchor.py` is logically separate from `operator.py`.
* The operator uses the anchor signal; it does not define the metric.
* Iterations are traceable via append-only run logging.

---

# 4️⃣ Why this is useful

A minimal Common Good accelerator requires only:

1. **A persistent state**
2. **A hard external metric**
3. **An operator constrained by this metric**

Without a hard anchor → drift.
Without an operator → inertia.
Without state → no accumulation.
