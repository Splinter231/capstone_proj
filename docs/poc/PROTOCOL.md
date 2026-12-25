# PoC protocol: method labels from Defects4J and a first random forest

This protocol is committed before the dataset is built and before any model is trained. Any later change is listed in section 8 with its reason.

## 1. Why this component

The model and its training data are the riskiest part of the project (risks R1 and R2 in the Assignment 2 report). If defective methods cannot be labelled automatically, or if a model on method metrics is no better than "long methods are risky", the design has to change before the web application is built around it.

## 2. Technical questions and success criteria

| ID | Question | Success criterion |
| --- | --- | --- |
| P1 | Can methods be labelled automatically from the Defects4J patches with the project's own parser? | At least 80% of the 854 active bugs give at least one defective method |
| P2 | Does a random forest on the 15 method metrics beat the simple baselines on projects it has not seen? | Mean F1 over the test projects is higher than the mean F1 of **both** baselines (criterion E1 of Assignment 1) |
| P3 | Is the analysis fast enough without a GPU? | Parsing, metrics and scoring take at most 120 s for 10,000 lines (criterion S4) |
| P4 | Is the experiment repeatable? | Two complete evaluation runs give identical result files (criterion S8) |

## 3. Data and provenance

- Defects4J 3.0.1, https://github.com/rjust/defects4j, commit `8c16da8230843cdc918eaf4ddb449637f02b83c6`: the lists of active bugs and the minimized source patches.
- Source code of the projects: their public GitHub repositories, at the fixed revision named by Defects4J.
- JFreeChart (Chart, 26 bugs) is not included: Defects4J identifies its revisions by Subversion numbers, which do not exist in the GitHub mirror. So at most 828 of the 854 bugs are reachable. They still count in the denominator of P1.

## 4. Labels

1. The fixed file is read from the project repository. The Defects4J patch turns the fixed file into the buggy file; only the buggy file is used for features.
2. A changed code line of the buggy file marks the innermost method that contains it as **defective** (label 1). If the fix only adds lines, the method that surrounds the insertion point is marked. Blank lines and comment lines are ignored.
3. All other methods with a body in the same files are **not known to be defective** (label 0).
4. A bug whose fix changes no method that exists in the buggy version is counted, but gives no defective method.
5. Copies of a method (same tokens without comments) inside one project are merged into one record. The record is defective if any copy is defective.

## 5. Model and baselines

- **Model:** scikit-learn random forest, 300 trees, `min_samples_leaf=5`, `class_weight="balanced_subsample"`, other settings default. No tuning. Seeds 0–4; the mean over the seeds is reported.
- **Features:** the 15 metrics of `metrics.py`.
- **Baseline "method size":** reports methods with at least *t* lines of code.
- **Baseline "all methods":** reports every method.

## 6. Evaluation without leakage

- Leave-one-project-out: each project is the test project once, the other projects are the training data.
- A test method whose tokens also occur in the training data is removed from the test data.
- The decision threshold of the forest (from out-of-fold scores, 3 folds grouped by project) and the threshold *t* are chosen on the training projects only, to maximise F1.
- The test project is used once, for the final numbers.

## 7. Reported numbers

Precision, recall and F1 per project, their mean and standard deviation; average precision and ROC AUC; bugs found (share of bugs with at least one reported defective method); false positives. For the difference in F1 between the forest and the method size baseline: a 95% bootstrap interval over projects (10,000 resamples) and a two-sided Wilcoxon signed-rank test. These two describe the uncertainty and do not replace criterion P2.

**Decision rule.** P2 met: the forest on 15 metrics becomes the first model of the MVP. P2 not met: the pipeline is kept, the forest is not presented as better than the baseline, and features beyond size are planned before more work on the model.

## 8. Changes after the first commit

- 25 December 2026, before the first complete evaluation run: scores are computed with one thread. With several threads the last digits of a score differed between runs, which a test found. The model settings did not change.
- 25 December 2026, after the results: `poc/diagnose.py` was added to explain why P2 was not met. It is exploratory and does not change the answers to P1–P4.
