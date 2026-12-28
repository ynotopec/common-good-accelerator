# Minimal Architecture – Common Good Accelerator
(Reference Specification)

## 1. Fundamental Principle
Optimization does not arise from software architecture, but from the **resistance of reality**.
For there to be direction (improvement), there must be constraint (anchoring).

## 2. Irreducible Triad

1.  **State ($S$)**
    The current representation of the system.

2.  **Anchoring Function ($f$)**
    Measures the divergence between state $S$ and the Common Good.
    *Critical condition:* $f$ must be a **hard constraint** (data, oracle, rules), not a self-evaluation.

3.  **Update Operator ($\pi$)**
    The intelligence that transforms the error signal into a correction.

## 3. Formalization

The system is a directed recursive function:

[
S_{t+1} = \pi\big(S_t, f(S_t)\big)
]

**Details of the signal $f(S_t)$:**
It provides the **direction** of correction.
*   *Continuous case:* Mathematical gradient (magnitude + vector).
*   *Discrete case:* Binary signal, error report, or scalar score.

## 4. Security Invariant

Physical separation is optional.
Logical hierarchy is absolute:

> **The anchoring function $f$ constrains the operator $\pi$.**
> (Intelligence serves the metric; it does not define it.)

---

## 5. Measurement, decision and execution

```text
Observed outcome -> independent oracle -> {iteration, score}
                                              |
                        current? -- stale --> wait
                           |     -- invalid, missing or future --> stop
                          yes
                           v
                  error = 1 - score -> operator -> next value
                                                       |
                                         external executor (target)
                                                       |
                                               next outcome
```

**Implemented:** with `--anchor-file`, the runner reads the measurement,
updates `STATE.json` and appends to `RUNLOG.md`. A rejected measurement
must not advance either file. A rising `value` can coincide with a falling
`score`. The demo without an oracle cannot establish improvement.

**Target:** a separate executor may approve, bound or reject a proposal.
Only the oracle evaluates the resulting outcome. Give the runner read-only
access to measurements and no executor credentials. These are deployment
requirements, not permissions enforced by the Python modules. An iteration
match alone does not authenticate a measurement.

## Conclusion

The minimal system is:
**A persistent state ($S$) steered by an intelligence ($\pi$) constrained by measurable reality ($f$).**
