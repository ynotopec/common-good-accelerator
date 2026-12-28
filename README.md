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
├── examples/
│   └── compression.py
├── tests/
│   └── test_accelerator.py
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── project.md
└── README.md
```

Runtime files in `accelerator/` are ignored by Git. Back them up before
upgrading from a checkout that still tracks them.

## Quick start

Run the self-evaluating demo in a separate checkout from real measurements.
Both modes share the same state and log.

```bash
python -m accelerator.main --iterations 20
```

## External measurements

Start with a fresh checkout (iteration 0, value 0.2). The following example
simulates an oracle evaluating that initial state.

```bash
echo '{"iteration": 0, "score": 0.7}' > /tmp/oracle.json
python -m accelerator.main --iterations 20 --anchor-file /tmp/oracle.json
```

The first update persists `{"iteration": 1, "value": 0.23}`. The command
then prints a waiting message to stderr and exits successfully. Repeating it
with the same file leaves state and log unchanged. Have the oracle evaluate
the new state, publish the corresponding iteration and score together by
atomic file replacement, then rerun the command.

* The iteration must be a non-negative integer matching the current state.
  An older measurement raises `MeasurementPending` in Python. Earlier
  successful steps remain committed. Missing files, future iterations and
  malformed measurements cause a nonzero CLI exit.
* Scores must be finite JSON numbers in [0, 1]. Only the oracle supplies a
  score. The operator adjusts `value`, which can saturate even if the error
  remains high. Each log line associates the error with the input iteration.
* Use one runner and one oracle file per state history. Iteration numbers
  cannot detect a different history at the same iteration. Replace the
  oracle file after resetting or restoring state.

### Reproducible example: lossless compression

Run `python -m examples.compression` from the repository root. It compresses
this README and `project.md` in memory, using temporary state and logs.
The initial `value` selects gzip level 2, also the fixed control. After each
of ten updates the example evaluates the new level (`1 + round(8 * value)`).
The oracle checks exact decompression before scoring the fraction of bytes
saved, floored at zero. Compare final bytes with the control, not with `value`.

This is one local process, not a permission boundary. Results depend on the
corpus and gzip implementation. More compression effort can increase size;
this comparison does not establish superiority over a fixed higher level.

### Migration from PR #6

Legacy state `score` is read as `value` and migrated on the next successful
update. Update Python callers and CLI consumers to read `value`. Existing
oracle files need an `iteration` field based on the state actually evaluated.
Old log entries retain their original format.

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

* `anchor_function(state)` is a **placeholder** anchor: it computes the error as `1.0 - value` from the state's own value. Self-referential — it converges regardless of external reality. Scaffolding and tests only.
* `external_file_anchor(path)` returns an anchor that reads the measured score from a JSON file owned by an external process (`{"iteration": <int>, "score": <number>}`). Missing signal → fails loudly, no silent fallback to self-evaluation.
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
