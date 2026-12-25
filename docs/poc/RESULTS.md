# PoC results

Protocol: [PROTOCOL.md](PROTOCOL.md), committed before the experiment. Raw results: `poc/results/`.

| ID | Criterion | Result | Met |
| --- | --- | --- | --- |
| P1 | At least 80% of the 854 active bugs give a defective method | 786 bugs (92.0%) | Yes |
| P2 | Mean F1 of the forest higher than both baselines | forest 0.196, method size 0.241, all methods 0.147 | **No** |
| P3 | At most 120 s for 10,000 lines, no GPU | 0.08–0.10 s (metrics and scores, no explanations) | Yes |
| P4 | Two runs give identical files | Identical SHA-256 of `per_project.csv` and `summary.json` | Yes |

## Data

16 projects, 828 bugs, 36,546 records of methods, 19,625 after merging copies (1,347 defective). Of the 828 bugs, 786 are labelled, 31 change no existing method, and for 11 the source file or the patch could not be used. JFreeChart is missing (26 bugs).

Check of the labels: all 1,351 defective records lie in classes that Defects4J lists as modified for the same bug.

## Model and baselines

Mean over the 16 test projects (forest: mean over 5 seeds):

| Approach | Precision | Recall | F1 | Average precision | ROC AUC | Bugs found | False positives per project |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Random forest | 0.162 | 0.322 | 0.196 | 0.170 | 0.667 | 44.3% | 203 |
| Method size | 0.244 | 0.362 | 0.241 | 0.223 | 0.705 | 46.3% | 145 |
| All methods | 0.080 | 1.000 | 0.147 | 0.080 | 0.500 | 100% | 1,138 |

The forest is better than the size rule in 2 of 16 projects. Mean difference in F1: −0.045, 95% bootstrap interval −0.073 to −0.015, Wilcoxon p = 0.013.

## Diagnosis (exploratory, after the result)

`poc/diagnose.py`, average precision, mean over projects: forest with `min_samples_leaf` 5: 0.170; 50: 0.230; 100: 0.237; 200: 0.238; forest without lines of code (leaf 100): 0.236; logistic regression: 0.220; method size: 0.223.

- The PoC forest overfits. With stronger regularisation it reaches the level of the size rule.
- Even then it is higher in only 9 of 16 projects (leaf 100), so the 15 metrics hold little more than the size of the method.

These numbers come from the test projects. They explain the result and are not used to choose a model.

## Limits

- Only methods in files changed by a fix are used, so there are relatively more defective methods than in a whole project.
- Methods that no fix changed can still have unknown bugs; false positives are therefore an upper estimate.
- SpotBugs and PMD are not part of the PoC.
- Times were measured on a Linux machine with 2 virtual CPUs, not on the author's laptop.

## Decision

By the decision rule of the protocol the forest is not presented as better than the baseline. The labelling and the pipeline are kept; features beyond size come next, and a scorer must beat the size rule to be used ([ADR-003](../adr/0003-scorer-must-beat-method-size.md)).
