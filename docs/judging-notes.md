# Judging Notes

How Model Lineage Guard maps to the hackathon judging criteria
(track: Agents That Do Real Work / Production ML Agents).

## Use of DataHub

- Reads the context graph through the DataHub SDK: lineage walks
  (`scroll_lineage` with a relationships-API fallback for older servers),
  batched aspect fetches, and search (`app/datahub_client.py`).
- Uses the Agent Context Kit tool surface: `scan-all` discovers ML models
  through `datahub_agent_context.mcp_tools.search` inside a
  `DataHubContext` (`DataHubClient._list_ml_models_via_context_kit`).
- Writes back through MetadataChangeProposals: policy-controlled risk
  tags with dry-run preview, `--confirm`-gated apply, and an append-only
  audit log (`app/writeback.py`, `config/writeback_policy.json`).

## Technical Execution

- CI runs lint (ruff), strict typing (mypy), 50 unit tests, and a live
  integration job that boots DataHub via `datahub docker quickstart`,
  seeds lineage, scans it, and validates every artifact.
- Degrades gracefully: lineage scroll endpoint missing on older GMS
  builds, Context Kit unavailable, or no internet for the report's graph
  library — each has a tested fallback.

## Originality

- Extends DataHub rather than recreating it: DataHub stays the source of
  truth; the agent contributes cross-entity ML risk analysis (schema
  drift vs. feature recompute times, PII flow without exceptions,
  post-outcome feature leakage) that no single aspect exposes.

## Real-World Usefulness

- `--fail-on <severity>` turns a scan into a PR gate (exit code 3);
  `docs/github-action-example.yml` is a drop-in workflow.
- `pr_comment.md` is ready to post on a pull request; `report.html`
  gives platform teams a shareable, offline-capable risk view.
- Findings that need human judgment are excluded from automated
  write-back by policy, not by convention.

## Submission Quality

- README quickstart, screenshot, and architecture diagram up front.
- `examples/` ships generated reports, MCP dry-run payloads, and audit
  logs so judges can evaluate output quality without running anything.
- Two demo paths: `make demo` (live DataHub via Docker) and
  `make demo-offline` (deterministic, no network).

## Bonus: Open-Source Contribution

- Building this surfaced an SDK/server mismatch: the installed SDK
  exposes `scroll_lineage`, but quickstart GMS builds 404 on
  `/openapi/v3/lineage/scroll`. A ready-to-file issue draft with
  reproduction lives in `docs/upstream-scroll-404-issue.md`.

## Fastest judge path

```bash
make demo-offline   # no Docker needed
open examples/report.html
```

or with Docker available:

```bash
make demo
```
