"""Tests for CLI validation and safety behavior."""

import importlib
import sys
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) in sys.path:
    sys.path.remove(str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT))
sys.modules.pop("app", None)

cli_module = importlib.import_module("app.cli")
app = cli_module.app


def test_scan_rejects_malformed_urn_before_datahub_connection() -> None:
    result = CliRunner().invoke(app, ["scan", "not-a-urn"])

    assert result.exit_code != 0
    assert "Expected a DataHub URN" in result.output


def test_scan_all_caps_model_scans_before_loading_context(monkeypatch, tmp_path) -> None:
    scanned: list[str] = []

    class FakeSettings:
        gms_host = "http://example"

    class FakeClient:
        settings = FakeSettings()
        last_discovery_source = "Agent Context Kit"

        def list_ml_models(self) -> list[str]:
            return ["model-a", "model-b", "model-c"]

    def load_scan_context(
        client: FakeClient,
        urn: str,
        *,
        upstream_depth: int,
        max_breadth: int,
    ) -> dict[str, Any]:
        del client, upstream_depth, max_breadth
        scanned.append(urn)
        return {"target_urn": urn, "lineage": {}, "scan_started_at": "now"}

    def complete_scan(**kwargs: Any) -> None:
        del kwargs

    monkeypatch.setattr(cli_module, "DataHubClient", FakeClient)
    monkeypatch.setattr(cli_module, "_load_scan_context", load_scan_context)
    monkeypatch.setattr(cli_module, "_complete_scan", complete_scan)

    result = CliRunner().invoke(
        app,
        ["scan-all", "--max-downstream", "2", "--out", str(tmp_path)],
    )

    assert result.exit_code == 0
    assert "Warning: scan-all found 3 model(s); scanning first 2" in result.output
    assert scanned == ["model-a", "model-b"]


def test_demo_report_fail_on_high_exits_with_gate_code(tmp_path) -> None:
    result = CliRunner().invoke(
        app,
        ["demo-report", "--out", str(tmp_path), "--fail-on", "high"],
    )

    assert result.exit_code == cli_module.FAIL_ON_EXIT_CODE
    assert "at or above 'high' severity" in result.output


def test_demo_report_without_fail_on_exits_zero(tmp_path) -> None:
    result = CliRunner().invoke(app, ["demo-report", "--out", str(tmp_path)])

    assert result.exit_code == 0


def test_demo_report_rejects_invalid_fail_on_severity(tmp_path) -> None:
    result = CliRunner().invoke(
        app,
        ["demo-report", "--out", str(tmp_path), "--fail-on", "severe"],
    )

    assert result.exit_code == 2
    assert "severe" in result.output
