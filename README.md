# Model Lineage Guard

[![CI](https://github.com/ARasugit20/Model-Lineage-Guard/actions/workflows/ci.yml/badge.svg)](https://github.com/ARasugit20/Model-Lineage-Guard/actions/workflows/ci.yml)

Model Lineage Guard is a DataHub-aware CLI agent that scans ML lineage for production risks that usually hide between datasets, feature tables, models, and deployments: **schema-hash drift**, PII exposure, heuristic PII column classification, stale upstream data, freshness SLA breaches, missing ownership, feature leakage, model performance regression, and deployment config drift. It reads DataHub metadata, produces JSON/HTML/Markdown reports, and can write safe audit tags back to DataHub through MetadataChangeProposals.

License: Apache-2.0. Hackathon: Build with DataHub Agent Hackathon, Agents That Do Real Work / Production ML Agents track. Status: feature-complete on the seeded demo and CI DataHub instances — nine risk checks ([app/checks/__init__.py](app/checks/__init__.py)), JSON/HTML/Markdown reports ([app/report.py](app/report.py)), dry-run/apply write-back with audit log ([app/writeback.py](app/writeback.py)), a reusable `--fail-on` CI gate Action ([.github/actions/lineage-guard-gate/action.yml](.github/actions/lineage-guard-gate/action.yml)), and a CI job that boots real DataHub, applies write-back, and reads tags back ([.github/workflows/ci.yml](.github/workflows/ci.yml), [scripts/verify_writeback.py](scripts/verify_writeback.py)).

**Demo video:** [~90-second walkthrough](docs/evidence/demo.mp4) (CLI scan, flagged PII column, `--fail-on high` gate blocking with exit code 3) | Demo script: [docs/demo-video-script.md](docs/demo-video-script.md) | Sample PR comment: [examples/pr_comment.md](examples/pr_comment.md) | HTML report: [examples/report.html](examples/report.html)

Metric: one offline scan of `credit_risk_v3` over the seeded demo lineage surfaces 11 findings (2 critical, 7 high, 2 medium); `make demo-offline` measured **2.39s** wall-clock on MacBook Air, Apple M3 (8-core), 16 GB RAM.

**Portfolio gap:** no demo GIF or animated screenshot loop yet — the MP4 walkthrough above is the only motion demo. A short GIF of the HTML lineage graph or `--fail-on high` exit would help profile pins and LinkedIn.

Tech stack: Python 3.11+, Typer, acryl-datahub, datahub-agent-context, Jinja2, vis-network, pytest, ruff, mypy.

![Model Lineage Guard HTML report: severity-colored lineage graph and risk findings](docs/assets/report.png)

## How it works

```mermaid
flowchart LR
  DataHub[(DataHub<br>context graph)] -->|SDK + Agent Context Kit| Client[DataHubClient]
  Client --> Context[Scan context]
  Context --> Checks[9 risk checks]
  Checks --> Report[RiskReport]
  Report --> HTML[report.html<br>lineage graph]
  Report --> JSON[report.json]
  Report --> MD[pr_comment.md]
  Report -->|--fail-on| Gate[CI gate<br>exit 3]
  Report --> MCP[audit-tag MCPs]
  MCP -->|dry-run / apply --confirm| DataHub
```

## Governance checks (CCC / Kyndryl language)

| Check | `check_name` | What it flags |
| --- | --- | --- |
| Schema-hash drift | `schema_drift` | Upstream schema changed after downstream feature computation (maps to CCC “schema-hash drift”) |
| PII exposure | `pii_exposure` | Tagged/sensitive columns in lineage without an approved exception |
| PII column classification | `pii_column_classification` | **Heuristic** regex/keyword match on column names or sample values — not ML classification |
| Stale upstream data | `stale_dataset` | Dataset exceeded its declared refresh cadence |
| Freshness SLA | `freshness_sla` | Table not updated within a configurable SLA window (`check_params.freshness_sla.max_age_hours`) |
| Missing ownership | `missing_owner` | Lineage entity has no registered owner |
| Feature leakage | `feature_leakage_risk` | Feature may use post-outcome information |
| Performance regression | `model_performance_regression` | Model metric regressed below baseline |
| Deploy-config drift | `deployment_config_drift` | Deployment config differs from expected production settings |

The **PII column classification** check is intentionally heuristic (regex on names like `email`, `ssn`, `phone`, plus sample-value patterns). It is a triage signal for data stewards, not an automated ML classifier — say that plainly in interviews.

## Caught risk: before and after

On the seeded demo lineage written by [scripts/seed_demo_lineage.py](scripts/seed_demo_lineage.py) (and the matching offline context used by `make demo-offline`), individual facts already live in DataHub as separate aspects — PII tags on `raw_transactions.email`, an unapproved PII flag on `user_risk_features`, and a post-outcome column `chargeback_resolved_at`. Nothing connects them into one risk signal until the agent scans the lineage graph.

After one `mlguard scan` of `credit_risk_v3`, three representative findings from the generated [examples/pr_comment.md](examples/pr_comment.md) artifact:

| Severity | Check | Entity | Finding |
| --- | --- | --- | --- |
| critical | pii_exposure | `urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)` | PII flows into model lineage without an approved exception |
| critical | pii_exposure | `urn:li:mlFeatureTable:(urn:li:dataPlatform:demo,user_risk_features)` | PII flows into model lineage without an approved exception |
| high | feature_leakage_risk | `urn:li:mlFeature:(user_risk_features,chargeback_resolved_at)` | Feature may use post-outcome information |

The full demo artifact contains **11 findings** (2 critical, 7 high, 2 medium) across the seeded lineage. With `--fail-on high`, the same scan exits **3** ([app/cli.py](app/cli.py)), which the reusable gate Action verifies ([.github/actions/lineage-guard-gate/action.yml](.github/actions/lineage-guard-gate/action.yml)). Dry-run write-back builds 4 audit-tag MCP payloads ([examples/mcp_dryrun.json](examples/mcp_dryrun.json)); the remaining 7 findings are withheld for human review by policy ([config/writeback_policy.json](config/writeback_policy.json)).

## Quickstart

### Offline demo (no Docker)

Requires **Python 3.11+**:

```bash
pip install model-lineage-guard
mlguard demo-report --out out/demo --write-back dry-run
open out/demo/report.html   # macOS; or open the file in your browser
```

To regenerate the committed examples from a clone:

```bash
git clone https://github.com/ARasugit20/Model-Lineage-Guard.git
cd Model-Lineage-Guard
pip install -e .
make demo-offline
open examples/report.html
```

This regenerates [examples/report.html](examples/report.html) (11 findings on the seeded demo lineage), [examples/pr_comment.md](examples/pr_comment.md), and write-back preview artifacts. Pre-generated copies are also committed under `examples/` if you prefer to inspect without running anything.

### Live demo (Docker)

One-command live demo on a machine with Docker available:

```bash
make demo
```

## How To Demo In 3 Minutes

1. Run `make demo-offline` if Docker is unavailable, or `make demo` with Docker running.
2. Open `examples/sample_report.html` and point at the lineage graph first.
3. Filter findings by severity and check type.
4. Open `examples/sample_mcp_dryrun.json` to show safe write-back payloads.
5. Open `examples/sample_writeback_audit.jsonl` to show the audit trail.
6. Explain that live apply mode requires `--write-back apply --confirm`.

Manual live DataHub path:

```bash
pip install acryl-datahub model-lineage-guard
datahub docker quickstart
pip install -e ".[dev]"   # contributors only: repo scripts and tests
python3 scripts/seed_demo_lineage.py
mlguard scan 'urn:li:mlModel:(urn:li:dataPlatform:demo,credit_risk_v3,PROD)' --out out/credit_risk_v3 --write-back dry-run
```

Offline artifact preview, useful when Docker is not available:

```bash
pip install model-lineage-guard
mlguard demo-report --out out/demo --write-back dry-run
```

Then open `out/demo/report.html`. Pre-generated copies are in [examples/report.html](examples/report.html).

## Environment

Create `.env` from `.env.example` when scanning live DataHub:

```bash
DATAHUB_GMS_HOST=http://localhost:8080
DATAHUB_TOKEN=
```

`DATAHUB_GMS_HOST` points to DataHub GMS. `DATAHUB_TOKEN` is optional for local quickstart and required for authenticated DataHub instances.

## Commands

Scan one entity and write reports:

```bash
mlguard scan 'urn:li:mlModel:(urn:li:dataPlatform:demo,credit_risk_v3,PROD)' --out out/credit_risk_v3 --write-back dry-run
```

Scan all visible ML models:

```bash
mlguard scan-all --out out/all-models --write-back dry-run
```

Generate deterministic demo reports without connecting to DataHub:

```bash
mlguard demo-report --out examples --write-back dry-run
```

Gate a CI job on scan results: `--fail-on <severity>` makes any command
exit with code 3 when a finding at or above that severity exists, so a
pull request can be blocked on lineage risk. Use the reusable Action at
[.github/actions/lineage-guard-gate/action.yml](.github/actions/lineage-guard-gate/action.yml)
(see [docs/github-action-example.yml](docs/github-action-example.yml)):

```bash
mlguard scan '<urn>' --out out/scan --write-back dry-run --fail-on high
```

Tune the check suite per deployment with `--check-config`: a JSON file
that disables checks or overrides their severities (validated up front,
with clear errors for unknown checks). See
[config/checks.example.json](config/checks.example.json):

```bash
mlguard scan '<urn>' --out out/scan --check-config config/checks.example.json
```

Freshness SLA window example (`config/checks.example.json` sets `max_age_hours: 168`).

Real stdout from `mlguard demo-report --out examples --write-back dry-run`:

```text
Target: urn:li:mlModel:(urn:li:dataPlatform:demo,credit_risk_v3,PROD)
Upstream edges: 3
Downstream edges: 2
Findings: 11
  [high] Upstream schema changed after feature computation (schema_drift)
  [critical] PII flows into model lineage without an approved exception (pii_exposure)
  [critical] PII flows into model lineage without an approved exception (pii_exposure)
  [high] Heuristic PII column classification matched (pii_column_classification)
  [high] Upstream dataset is stale for its declared cadence (stale_dataset)
  [high] Dataset exceeded freshness SLA (freshness_sla)
  [medium] Lineage entity has no registered owner (missing_owner)
  [high] Feature may use post-outcome information (feature_leakage_risk)
  [high] Feature may use post-outcome information (feature_leakage_risk)
  [high] Model performance regressed below baseline (model_performance_regression)
  [medium] Deployment config drift detected (deployment_config_drift)
JSON report: examples/report.json
HTML report: examples/report.html
PR comment: examples/pr_comment.md
Write-back dry-run MCP JSON: examples/mcp_dryrun.json
Write-back audit log: examples/writeback_audit.jsonl
Human-review-only findings excluded from write-back:
  stale_dataset: Upstream dataset is stale for its declared cadence
  feature_leakage_risk: Feature may use post-outcome information
  feature_leakage_risk: Feature may use post-outcome information
  model_performance_regression: Model performance regressed below baseline
  deployment_config_drift: Deployment config drift detected
```

## Write-Back

Write-back defaults to **dry-run** for `scan`, `scan-all`, and `demo-report`. That is deliberate for governance tooling: scans preview audit-tag MCP payloads and write an audit log without mutating DataHub unless an operator explicitly opts into `--write-back apply --confirm`.

```bash
mlguard scan '<urn>'
mlguard scan '<urn>' --write-back apply --confirm
```

Dry-run builds MCP payloads and writes them to `mcp_dryrun.json` without sending anything to DataHub. Apply mode requires `--confirm` and emits one MCP at a time through the DataHub SDK.

Safe write-back currently adds risk tags for schema drift, PII exposure, and missing owner findings. Stale dataset and feature leakage findings are flagged for human review only and excluded from automated write-back.

See [examples/sample_mcp_dryrun.json](examples/sample_mcp_dryrun.json).
Dry-run/apply decisions are logged to `writeback_audit.jsonl`; see [examples/sample_writeback_audit.jsonl](examples/sample_writeback_audit.jsonl).

Policy lives in [config/writeback_policy.json](config/writeback_policy.json). Edit it to change severity thresholds, eligible checks, allowed entity types, and tag names.

## Reports

Every scan writes:

- `report.json`: machine-readable report
- `report.html`: static visual report with an interactive vis-network lineage graph, falling back to a built-in static SVG graph when no internet is available
- `pr_comment.md`: GitHub PR-comment-ready Markdown summary

Generated samples:

- [examples/sample_report.json](examples/sample_report.json)
- [examples/sample_report.html](examples/sample_report.html)
- [examples/sample_report.md](examples/sample_report.md)

## Testing

Run all local checks:

```bash
make test
```

This runs:

```bash
ruff check .
mypy app/
pytest -q
```

Unit tests mock DataHub metadata and do not require a live DataHub instance. Live DataHub verification requires Docker and the official `datahub docker quickstart` runtime.

### Write-back is verified, not just claimed

CI does not stop at a dry run. On every push it boots a real DataHub,
seeds demo lineage, discovers models through the Agent Context Kit,
applies write-back with `--write-back apply --confirm`, and then reads
the tags back off the live entities with
[scripts/verify_writeback.py](scripts/verify_writeback.py). A dry run
only proves a payload was built; this proves it landed in DataHub. If a
tag is missing, the build fails.

## Packaging

Install from PyPI:

```bash
pip install model-lineage-guard
mlguard --help
```

Build a wheel locally:

```bash
python -m pip install build
python -m build
pip install dist/model_lineage_guard-*.whl
mlguard --help
```

## Known limitations

These are real and stated plainly rather than hidden behind the demo.

- **Downstream lineage depends on DataHub's graph index.** Upstream
  lineage is recovered from entity aspects, which are immediately
  consistent, so a scan works the moment lineage is written. Downstream
  edges have no equivalent aspect and require the asynchronously
  populated index. On a cold instance a live scan reports `Downstream
  edges: 0` until indexing catches up.
- **A live scan finds fewer risks than the offline demo.** The seeded
  live instance currently yields 3 findings where `demo-report` yields 11,
  because deployment-side checks depend on the downstream edges above.
  Both numbers are real output; neither is staged.
- **`scan-all` discovery can return zero models on a cold instance** if
  the search index has not caught up.
  `scripts/seed_demo_lineage.py` waits for the index before returning,
  which is what makes discovery reliable in CI.
- **Live verification requires Docker.** Machines without Docker can run
  the full offline path (`make demo-offline`) and rely on the CI job for
  live-DataHub evidence.

## Two kinds of proof

The project separates what runs locally from what is verified against a
real DataHub:

| Proof | Where it runs | What it shows |
| --- | --- | --- |
| Offline walkthrough | `make demo-offline`, no Docker | Full 11-finding report, HTML graph, write-back preview, audit log |
| Live DataHub verification | CI integration job | Real DataHub boot, Agent Context Kit discovery, live scan, `--write-back apply --confirm`, tags read back from the graph |

The offline path is for evaluating output quality quickly. The CI job is
the authoritative evidence that the agent reads from and writes to a real
DataHub instance.

## Roadmap

Shipped: DataHub client wrapper, nine risk checks with mocked tests, JSON/HTML/Markdown reporting with generated examples, safe write-back dry-run/apply flow with audit logging, reusable `--fail-on` CI gate Action, a live-DataHub integration job in CI, per-deployment check configuration (`--check-config`), lineage caching with breadth limits, and an offline-capable HTML report.

Next: extra governance/model-eval checks, per-check threshold tuning beyond severity, and a PyPI release.

Out of scope: multi-tenant auth, raw warehouse connectors, and a persistent database. DataHub is the source of truth.

Additional docs:

- [Architecture](docs/architecture.md)
- [Write-back safety](docs/writeback-safety.md)
- [Write-back policy](docs/writeback-policy.md)
- [Live DataHub verification](docs/live-datahub-verification.md)
- [Submission checklist](docs/submission-checklist.md)
- [Judging notes](docs/judging-notes.md)
- [Devpost description draft](docs/devpost-description.md)
