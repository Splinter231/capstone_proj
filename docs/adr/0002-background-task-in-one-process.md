# ADR-002: Run the analysis as a background task in the web process

- **Status:** accepted, 25 December 2026; planned for week 9 (until then the analysis runs inside the request)
- **Requirements:** FR-12 (status), NFR-01 (time), NFR-06, NFR-10 (one command)

## Issue

The user must see a status and the page must not wait for the analysis. How is the analysis started and where is its state kept?

## Evidence

Measured without explanations: 0.9 s for 108,209 lines (Commons Lang), 0.07 s for 8,077 lines (`poc/results/time.csv`). SHAP explanations will add time.

## Options

| Criterion | A. Inside the request | B. Background task in the web process, state in SQLite | C. Separate worker with a queue (for example Celery and Redis) |
| --- | --- | --- | --- |
| Status page (FR-12) | No | Yes | Yes |
| Processes to start (NFR-10) | 1 | 1 | 3 |
| Analysis survives a restart | No | No, the job is marked as failed | Yes |
| Several analyses in parallel | Limited | Limited | Yes |
| Effort | 0 h | about 6 h | about 14 h |

## Decision

Option B. One user on one computer does not need a queue, and one command must start the system. Option A is enough for speed today, but gives no status and no saved report.

## Consequences

- The PoC timing shows that the status page is not urgent, so rule checks and explanations are built first.
- A job row is written before the task starts. At start-up, jobs that are still "queued" or "running" are set to "failed".
- The pipeline (`analyse`) knows nothing about jobs or HTTP, so a worker can call it later without changes.
- If explanations make an analysis longer than 2 minutes, only the reported methods are explained.
