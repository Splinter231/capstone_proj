# Implementation status, 25 December 2026

Core scenario: a developer uploads a Java project and gets its methods sorted by risk, with the defect category and an explanation.

| Step | Now | Missing for the Midterm (week 5) |
| --- | --- | --- |
| Upload `.java` or ZIP, clear messages for bad files | Works | — |
| Parse, find methods, 15 metrics | Works | — |
| Score from 0 to 1, same input gives the same score | Works with the PoC forest; marked as experimental in the report | — |
| Report sorted by score with file, class, method, lines | Works | Filter by minimum score |
| Defect category (rule checks) | — | Null dereference check |
| Explanation with three factors | — | SHAP values in plain words |

After the Midterm: resource check, saved jobs and status, better features, SpotBugs and PMD.
