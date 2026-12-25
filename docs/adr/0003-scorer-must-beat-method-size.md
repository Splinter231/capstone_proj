# ADR-003: A scorer is used in the report only if it beats the method size

- **Status:** accepted, 25 December 2026, after the PoC
- **Requirements:** FR-04, FR-13, FR-14, NFR-02, NFR-03; criterion E1

## Issue

In the PoC the random forest on 15 metrics had a mean F1 of 0.196, the rule "report long methods" 0.240 (`docs/poc/RESULTS.md`). What gives the score in the report, and how is the next model chosen without using the test projects?

## Options

| Criterion | A. Keep the PoC forest | B. Sort by method size, no model | C. One scorer interface with a quality gate | D. Replace the forest by a neural network on code |
| --- | --- | --- | --- | --- |
| Meets E1 | No | Not applicable | Only a scorer that passes is used | Unknown |
| Objective 4 (random forest) kept | Yes | No | Yes | No |
| Effort | 0 h | 1 h | about 13 h with new features | over 40 h, no GPU |
| Works if learning fails | No | Yes | Yes, the size scorer is the fallback | No |
| Local, explainable (NFR-05, FR-07) | Yes | Yes | Yes | Hard to explain |

## Decision

Option C. The pipeline calls `scores(metrics)` and `threshold` and does not know which scorer is behind them.

1. Candidates are forests with stronger regularisation and with new features (rule check results, position of the method inside its file, null and resource use).
2. They are compared by cross-validation on the **training** projects only.
3. The winner is used only if its mean F1 over the training projects is higher than that of the size scorer. Otherwise the size scorer is used and the report says so.

## Consequences

- The web application does not change when the model changes.
- The diagnosis of the PoC used the test projects, so a later result on the same projects can be slightly optimistic. The final check therefore uses GitBug-Java, which was not touched (PB-19).
- Until the gate exists (PB-09), the thin version keeps the PoC forest and the report calls it experimental.
- Work on the model is limited to about 13 hours and stops on 24 January 2027.
