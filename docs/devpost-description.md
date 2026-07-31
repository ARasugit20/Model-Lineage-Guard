# Devpost Submission Text (ready to paste)

Track: Agents That Do Real Work / Production ML Agents

## Inspiration

Production ML incidents rarely start in the model. They start upstream: a
column type changes after features were computed, a PII field quietly
joins the feature set, a source table goes stale, an owner leaves. Each
fact lives in DataHub — but nobody connects them until something breaks.

## What it does

Model Lineage Guard is a CLI agent that scans DataHub ML lineage for
seven production risks: schema drift after feature computation, PII
exposure without an approved exception, stale upstream data, missing
ownership, post-outcome feature leakage, model performance regression,
and deployment config drift.

Every scan produces a machine-readable JSON report, an interactive HTML
report with a severity-colored lineage graph (works fully offline), and
a PR-ready Markdown comment. `--fail-on high` turns any scan into a CI
gate that blocks pull requests on lineage risk. With explicit
confirmation, the agent writes findings back to DataHub as audit tags
through MetadataChangeProposals — dry-run by default, policy-controlled,
and logged to an append-only audit trail. Findings that need human
judgment are excluded from automated write-back by policy.

## How we built it

Python 3.11 + Typer CLI. Metadata access goes through the DataHub SDK
(lineage walks with graceful fallbacks across server versions, batched
aspect fetches) and the Agent Context Kit tool surface (`mcp_tools.search`
inside a `DataHubContext` for model discovery). Reports render with
Jinja2 and vis-network, with a dependency-free SVG fallback when there is
no internet. CI runs ruff, strict mypy, 72 unit tests, and a live
integration job that boots DataHub with `datahub docker quickstart`,
seeds demo lineage, discovers models through the Agent Context Kit,
scans them, applies write-back with `--write-back apply --confirm`, and
then reads the tags back off the live entities. A dry run only proves a
payload was built; the build fails unless the tag is actually present in
DataHub.

## Challenges we ran into

The SDK exposes `scroll_lineage`, but quickstart GMS builds 404 on
`/openapi/v3/lineage/scroll` — and the SDK wraps the HTTP error in its
own `OperationalError`, which made naive fallback handling dead code. We
now probe once, remember server capability, and fall back to the
relationships API (issue draft ready to file upstream).

## Accomplishments we're proud of

A green live-DataHub integration pipeline, a write-back design that is
safe by default (dry-run, `--confirm`, policy file, audit log), and a
demo that works with no Docker and no internet.

## What's next

Check-threshold configuration files, more governance and model-eval
checks, and a scheduled mode that keeps risk tags continuously fresh.

## Built with

python, typer, acryl-datahub, datahub-agent-context, jinja2, vis-network,
pytest, mypy, ruff, github-actions, docker
