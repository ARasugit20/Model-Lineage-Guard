"""Typer command-line interface for Model Lineage Guard."""

import logging
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from click import ClickException

from app import __version__
from app.checks import KNOWN_CHECK_NAMES, run_checks
from app.checks.config import CheckConfig, load_check_config
from app.datahub_client import DataHubClient
from app.demo_context import demo_scan_context
from app.findings import SEVERITY_RANK, RiskReport, Severity
from app.report import render_html, render_json, render_markdown
from app.writeback import apply as apply_writeback
from app.writeback import (
    build_mcps,
    human_review_findings,
    mcps_to_dicts,
    render_mcp_json,
    write_audit_log,
)

app = typer.Typer(
    name="mlguard",
    help="Inspect DataHub ML lineage for production risk signals.",
    no_args_is_help=True,
)
LOGGER = logging.getLogger(__name__)


class WriteBackMode(StrEnum):
    """Supported DataHub write-back modes."""

    OFF = "off"
    DRY_RUN = "dry-run"
    APPLY = "apply"


# Exit code used when --fail-on finds qualifying findings, distinct from
# usage errors (2 is Click's usage-error code, so use 3).
FAIL_ON_EXIT_CODE = 3

_SEVERITY_COLORS: dict[Severity, str] = {
    Severity.CRITICAL: typer.colors.RED,
    Severity.HIGH: typer.colors.BRIGHT_RED,
    Severity.MEDIUM: typer.colors.YELLOW,
    Severity.LOW: typer.colors.CYAN,
}


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"mlguard {__version__}")
        raise typer.Exit


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option("--version", callback=_version_callback, help="Show the installed version."),
    ] = None,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "--debug", help="Enable debug logging."),
    ] = False,
) -> None:
    """Run Model Lineage Guard commands."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@app.command()
def scan(
    urn: Annotated[str, typer.Argument(help="DataHub URN of the dataset, model, or deployment.")],
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Directory where report artifacts will be written."),
    ] = Path("out"),
    write_back: Annotated[
        WriteBackMode,
        typer.Option("--write-back", help="DataHub write-back mode: off, dry-run, or apply."),
    ] = WriteBackMode.DRY_RUN,
    confirm: Annotated[
        bool,
        typer.Option("--confirm", help="Required with --write-back apply."),
    ] = False,
    max_depth: Annotated[
        int,
        typer.Option("--max-depth", help="Maximum upstream lineage depth to scan."),
    ] = 4,
    max_breadth: Annotated[
        int,
        typer.Option("--max-breadth", help="Maximum lineage edges per node to scan."),
    ] = 100,
    fail_on: Annotated[
        Severity | None,
        typer.Option(
            "--fail-on",
            help="Exit with a non-zero status if any finding is at or above this severity.",
        ),
    ] = None,
    check_config: Annotated[
        Path | None,
        typer.Option(
            "--check-config",
            help="JSON file disabling checks or overriding their severities.",
        ),
    ] = None,
) -> None:
    """Scan one DataHub entity for lineage risks."""
    _validate_urn(urn)
    config = _load_check_config(check_config)
    client = DataHubClient()
    context = _load_scan_context(
        client,
        urn,
        upstream_depth=max_depth,
        max_breadth=max_breadth,
    )
    report = _complete_scan(
        client=client,
        context=context,
        out=out,
        write_back=write_back,
        confirm=confirm,
        check_config=config,
    )
    _enforce_fail_on([report], fail_on)


@app.command("scan-all")
def scan_all(
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Directory where report artifacts will be written."),
    ] = Path("out"),
    write_back: Annotated[
        WriteBackMode,
        typer.Option("--write-back", help="DataHub write-back mode: off, dry-run, or apply."),
    ] = WriteBackMode.DRY_RUN,
    confirm: Annotated[
        bool,
        typer.Option("--confirm", help="Required with --write-back apply."),
    ] = False,
    max_depth: Annotated[
        int,
        typer.Option("--max-depth", help="Maximum upstream lineage depth to scan."),
    ] = 4,
    max_breadth: Annotated[
        int,
        typer.Option("--max-breadth", help="Maximum lineage edges per node to scan."),
    ] = 100,
    max_downstream: Annotated[
        int,
        typer.Option("--max-downstream", help="Maximum discovered ML models to scan."),
    ] = 50,
    fail_on: Annotated[
        Severity | None,
        typer.Option(
            "--fail-on",
            help="Exit with a non-zero status if any finding is at or above this severity.",
        ),
    ] = None,
    check_config: Annotated[
        Path | None,
        typer.Option(
            "--check-config",
            help="JSON file disabling checks or overriding their severities.",
        ),
    ] = None,
) -> None:
    """Scan all DataHub ML models visible to the configured client."""
    config = _load_check_config(check_config)
    client = DataHubClient()
    models = client.list_ml_models()
    typer.echo(f"Connected to DataHub at {client.settings.gms_host}")
    typer.echo(f"Discovered {len(models)} ML model(s) via {client.last_discovery_source}.")
    if max_downstream < 1:
        raise typer.BadParameter("--max-downstream must be at least 1.")
    if len(models) > max_downstream:
        typer.echo(
            "Warning: scan-all found "
            f"{len(models)} model(s); scanning first {max_downstream}. "
            "Increase --max-downstream to scan more."
        )
        models = models[:max_downstream]
    reports = []
    for model in models:
        typer.echo(f"  {model}")
        model_out = out / _safe_dir_name(model)
        context = _load_scan_context(
            client,
            model,
            upstream_depth=max_depth,
            max_breadth=max_breadth,
        )
        reports.append(
            _complete_scan(
                client=client,
                context=context,
                out=model_out,
                write_back=write_back,
                confirm=confirm,
                check_config=config,
            )
        )
    _enforce_fail_on(reports, fail_on)


@app.command("demo-report")
def demo_report(
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Directory where demo artifacts will be written."),
    ] = Path("examples"),
    write_back: Annotated[
        WriteBackMode,
        typer.Option("--write-back", help="Demo write-back mode: off or dry-run."),
    ] = WriteBackMode.DRY_RUN,
    fail_on: Annotated[
        Severity | None,
        typer.Option(
            "--fail-on",
            help="Exit with a non-zero status if any finding is at or above this severity.",
        ),
    ] = None,
    check_config: Annotated[
        Path | None,
        typer.Option(
            "--check-config",
            help="JSON file disabling checks or overriding their severities.",
        ),
    ] = None,
) -> None:
    """Generate report artifacts from the built-in seeded demo context."""
    if write_back == WriteBackMode.APPLY:
        raise typer.BadParameter("demo-report does not apply write-back to DataHub.")
    config = _load_check_config(check_config)
    context = demo_scan_context()
    report = _complete_scan(
        client=None,
        context=context,
        out=out,
        write_back=write_back,
        confirm=False,
        check_config=config,
    )
    _enforce_fail_on([report], fail_on)


def _complete_scan(
    *,
    client: DataHubClient | None,
    context: dict[str, object],
    out: Path,
    write_back: WriteBackMode,
    confirm: bool,
    check_config: CheckConfig | None = None,
) -> RiskReport:
    if write_back == WriteBackMode.APPLY and not confirm:
        raise typer.BadParameter("--write-back apply requires --confirm.")

    findings = run_checks(context, check_config)
    target_urn = str(context["target_urn"])
    lineage = context["lineage"]
    if not isinstance(lineage, dict):
        raise typer.BadParameter("Scan context is missing lineage metadata.")
    report = RiskReport(
        target_urn=target_urn,
        findings=findings,
        lineage=lineage,
        scan_started_at=str(context["scan_started_at"]),
        writeback_applied=write_back == WriteBackMode.APPLY,
        writeback_dry_run=write_back == WriteBackMode.DRY_RUN,
    )
    mcps = build_mcps(report) if write_back != WriteBackMode.OFF else []
    mcp_path = render_mcp_json(mcps, out) if write_back == WriteBackMode.DRY_RUN else None
    audit_path = None
    if write_back == WriteBackMode.DRY_RUN:
        audit_path = write_audit_log(
            mcps=mcps,
            out_dir=out,
            mode="dry-run",
            outcome="previewed",
        )
    emitted = []
    if write_back == WriteBackMode.APPLY:
        if client is None:
            raise typer.BadParameter("A live DataHub client is required for write-back apply.")
        emitted = apply_writeback(client, mcps, audit_dir=out)

    json_path = render_json(report, out)
    html_path = render_html(
        report,
        lineage,
        out,
        mcp_payloads=mcps_to_dicts(mcps),
        datahub_base_url=client.settings.gms_host if client else None,
    )
    markdown_path = render_markdown(report, out)

    typer.echo(f"Target: {target_urn}")
    typer.echo(f"Upstream edges: {len(lineage.get('upstream', []))}")
    typer.echo(f"Downstream edges: {len(lineage.get('downstream', []))}")
    typer.echo(f"Findings: {len(findings)}")
    for finding in findings:
        typer.secho(
            f"  [{finding.severity}] {finding.title} ({finding.check_name})",
            fg=_SEVERITY_COLORS[finding.severity],
            bold=finding.severity == Severity.CRITICAL,
        )
    typer.echo(f"JSON report: {json_path}")
    typer.echo(f"HTML report: {html_path}")
    typer.echo(f"PR comment: {markdown_path}")
    if mcp_path:
        typer.echo(f"Write-back dry-run MCP JSON: {mcp_path}")
    if audit_path:
        typer.echo(f"Write-back audit log: {audit_path}")
    if human_review_findings(report):
        typer.echo("Human-review-only findings excluded from write-back:")
        for finding in human_review_findings(report):
            typer.echo(f"  {finding.check_name}: {finding.title}")
    if emitted:
        typer.echo(f"Write-back applied MCPs: {len(emitted)}")
        for entity_urn in emitted:
            typer.echo(f"  emitted: {entity_urn}")
    return report


def _enforce_fail_on(reports: list[RiskReport], fail_on: Severity | None) -> None:
    """Exit non-zero when any finding meets or exceeds the --fail-on severity."""
    if fail_on is None:
        return
    threshold = SEVERITY_RANK[fail_on]
    gating = [
        finding
        for report in reports
        for finding in report.findings
        if SEVERITY_RANK[finding.severity] >= threshold
    ]
    if gating:
        typer.secho(
            f"Failing: {len(gating)} finding(s) at or above '{fail_on}' severity "
            f"(exit code {FAIL_ON_EXIT_CODE}).",
            fg=typer.colors.RED,
            bold=True,
        )
        raise typer.Exit(FAIL_ON_EXIT_CODE)


def _load_check_config(path: Path | None) -> CheckConfig | None:
    """Load and validate --check-config before any DataHub connection is made."""
    if path is None:
        return None
    try:
        config = load_check_config(path, KNOWN_CHECK_NAMES)
    except ValueError as exc:
        raise typer.BadParameter(str(exc), param_hint="--check-config") from exc
    if not config.is_noop:
        disabled = ", ".join(sorted(config.disabled_checks)) or "none"
        overrides = (
            ", ".join(
                f"{name}={severity.value}"
                for name, severity in sorted(config.severity_overrides.items())
            )
            or "none"
        )
        typer.echo(f"Check config: disabled=[{disabled}] severity_overrides=[{overrides}]")
    return config


def _safe_dir_name(urn: str) -> str:
    return "".join(character if character.isalnum() else "-" for character in urn).strip("-")


def _validate_urn(urn: str) -> None:
    if not urn.startswith("urn:li:"):
        raise typer.BadParameter("Expected a DataHub URN starting with 'urn:li:'.")


def _load_scan_context(
    client: DataHubClient,
    urn: str,
    *,
    upstream_depth: int = 4,
    max_breadth: int = 100,
) -> dict[str, object]:
    try:
        return client.scan_context(
            urn,
            upstream_depth=upstream_depth,
            max_breadth=max_breadth,
        )
    except Exception as exc:
        LOGGER.debug("DataHub scan context load failed", exc_info=exc)
        raise ClickException(
            f"Could not read DataHub lineage for {urn} at {client.settings.gms_host}. "
            "Is DataHub running, and are DATAHUB_GMS_HOST/DATAHUB_TOKEN correct?"
        ) from exc
