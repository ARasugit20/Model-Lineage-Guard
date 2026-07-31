# Changelog

## Hackathon Build-Out

- Added CI with Ruff, mypy, and pytest.
- Implemented DataHub metadata and lineage scan context collection.
- Added five production ML risk checks: schema drift, PII exposure, stale dataset, missing owner, and feature leakage risk.
- Added stable `Finding` and `RiskReport` serialization.
- Added JSON, HTML, and Markdown report renderers.
- Added a static HTML lineage graph using vis-network.
- Implemented DataHub write-back MCP construction for safe audit tags.
- Added dry-run and apply write-back modes with an explicit `--confirm` safety rail for apply.
- Added deterministic demo artifact generation.
- Added `make test`, `make demo`, and `make demo-offline` targets.
- Added generated examples and judge-facing documentation.
- Added a `--fail-on <severity>` CI gate to `scan`, `scan-all`, and `demo-report` (exit code 3), making the GitHub Action example a real PR gate.
- Added severity-colored CLI finding output.
- Added an offline SVG fallback for the HTML lineage graph so reports render without internet access, plus a responsive single-column layout on narrow screens.
- Fixed lineage node labels for two-part URNs (e.g. `mlFeature`, `mlFeatureTable`), which previously showed the raw URN.
- Fixed the live-DataHub integration failure: fall back to the relationships API when the server 404s `/openapi/v3/lineage/scroll` (older quickstart GMS builds), and stop retrying deterministic 4xx responses.
- Added `--check-config`: a validated JSON file that disables checks or overrides their severities per deployment (`config/checks.example.json`).
- Fixed the GitHub Action example to install from the repository instead of an unpublished PyPI name.
- CI now proves the write-back loop end to end: it applies MCPs to a live DataHub and reads the tags back with `scripts/verify_writeback.py`, and exercises Agent Context Kit model discovery via `scan-all`.
- `scan-all` now reports which API served discovery (Agent Context Kit or graph search) instead of falling back silently.
- Routed `scan-all` model discovery through the Agent Context Kit search tool (`mcp_tools.search` in a `DataHubContext`), with the graph search API as fallback.
- Added a README report screenshot and architecture diagram, rubric-mapped judging notes, a ready-to-paste Devpost description, a timed demo-video script, and an upstream SDK issue draft.
