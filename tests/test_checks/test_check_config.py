"""Tests for the optional check configuration file."""

import json
from pathlib import Path

import pytest

from app.checks import KNOWN_CHECK_NAMES, run_checks
from app.checks.config import CheckConfig, load_check_config
from app.demo_context import demo_scan_context
from app.findings import Severity


def _write(tmp_path: Path, payload: object) -> Path:
    path = tmp_path / "checks.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_load_check_config_parses_disabled_and_overrides(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        {"disabled": ["pii_exposure"], "severity_overrides": {"missing_owner": "critical"}},
    )

    config = load_check_config(path, KNOWN_CHECK_NAMES)

    assert config.disabled_checks == frozenset({"pii_exposure"})
    assert config.severity_overrides == {"missing_owner": Severity.CRITICAL}
    assert not config.is_noop


def test_load_check_config_rejects_unknown_check_name(tmp_path: Path) -> None:
    path = _write(tmp_path, {"disabled": ["not_a_check"]})

    with pytest.raises(ValueError, match="Unknown check name"):
        load_check_config(path, KNOWN_CHECK_NAMES)


def test_load_check_config_rejects_invalid_severity(tmp_path: Path) -> None:
    path = _write(tmp_path, {"severity_overrides": {"missing_owner": "severe"}})

    with pytest.raises(ValueError, match="Invalid severity"):
        load_check_config(path, KNOWN_CHECK_NAMES)


def test_load_check_config_rejects_unknown_keys(tmp_path: Path) -> None:
    path = _write(tmp_path, {"disable": ["missing_owner"]})

    with pytest.raises(ValueError, match="Unknown check config key"):
        load_check_config(path, KNOWN_CHECK_NAMES)


def test_load_check_config_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not found"):
        load_check_config(tmp_path / "absent.json", KNOWN_CHECK_NAMES)


def test_run_checks_skips_disabled_checks() -> None:
    context = demo_scan_context()
    baseline = {finding.check_name for finding in run_checks(context)}
    assert "pii_exposure" in baseline

    config = CheckConfig(disabled_checks=frozenset({"pii_exposure"}))
    remaining = {finding.check_name for finding in run_checks(demo_scan_context(), config)}

    assert "pii_exposure" not in remaining
    assert remaining == baseline - {"pii_exposure"}


def test_run_checks_applies_severity_overrides() -> None:
    config = CheckConfig(severity_overrides={"missing_owner": Severity.CRITICAL})

    findings = run_checks(demo_scan_context(), config)
    owner_findings = [f for f in findings if f.check_name == "missing_owner"]

    assert owner_findings
    assert all(f.severity == Severity.CRITICAL for f in owner_findings)


def test_load_check_config_parses_check_params(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        {"check_params": {"freshness_sla": {"max_age_hours": 48}}},
    )

    config = load_check_config(path, KNOWN_CHECK_NAMES)

    assert config.check_params == {"freshness_sla": {"max_age_hours": 48}}


def test_shipped_example_config_is_valid() -> None:
    example = Path(__file__).resolve().parents[2] / "config" / "checks.example.json"

    config = load_check_config(example, KNOWN_CHECK_NAMES)

    assert not config.is_noop
