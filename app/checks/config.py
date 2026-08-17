"""Load and validate the optional check configuration file."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.findings import Severity


@dataclass(frozen=True)
class CheckConfig:
    """Per-deployment tuning for the check suite."""

    disabled_checks: frozenset[str] = frozenset()
    severity_overrides: dict[str, Severity] = field(default_factory=dict)
    check_params: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def is_noop(self) -> bool:
        return not self.disabled_checks and not self.severity_overrides and not self.check_params


def load_check_config(path: Path, known_checks: frozenset[str]) -> CheckConfig:
    """Parse a check config JSON file, rejecting unknown checks and severities.

    Expected shape:
        {
          "disabled": ["deployment_config_drift"],
          "severity_overrides": {"missing_owner": "high"}
        }
    """
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Check config file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Check config is not valid JSON ({path}): {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"Check config must be a JSON object, got {type(payload).__name__}.")

    unknown_keys = set(payload) - {"disabled", "severity_overrides", "check_params"}
    if unknown_keys:
        raise ValueError(
            f"Unknown check config key(s): {', '.join(sorted(unknown_keys))}. "
            "Expected 'disabled', 'severity_overrides', and/or 'check_params'."
        )

    disabled = payload.get("disabled", [])
    if not isinstance(disabled, list) or not all(isinstance(name, str) for name in disabled):
        raise ValueError("'disabled' must be a list of check names.")
    _reject_unknown_checks(disabled, known_checks)

    overrides_raw = payload.get("severity_overrides", {})
    if not isinstance(overrides_raw, dict):
        raise ValueError("'severity_overrides' must be an object of check name -> severity.")
    _reject_unknown_checks(overrides_raw, known_checks)
    overrides: dict[str, Severity] = {}
    for check_name, severity in overrides_raw.items():
        try:
            overrides[check_name] = Severity(severity)
        except ValueError as exc:
            valid = ", ".join(level.value for level in Severity)
            raise ValueError(
                f"Invalid severity {severity!r} for check '{check_name}'. Valid: {valid}."
            ) from exc

    check_params_raw = payload.get("check_params", {})
    if not isinstance(check_params_raw, dict):
        raise ValueError("'check_params' must be an object of check name -> parameter object.")
    _reject_unknown_checks(check_params_raw, known_checks)
    check_params: dict[str, dict[str, Any]] = {}
    for check_name, params in check_params_raw.items():
        if not isinstance(params, dict):
            raise ValueError(f"'check_params.{check_name}' must be a JSON object.")
        check_params[check_name] = params

    return CheckConfig(
        disabled_checks=frozenset(disabled),
        severity_overrides=overrides,
        check_params=check_params,
    )


def _reject_unknown_checks(names: list[str] | dict[str, object], known: frozenset[str]) -> None:
    unknown = sorted(set(names) - known)
    if unknown:
        raise ValueError(
            f"Unknown check name(s): {', '.join(unknown)}. Known: {', '.join(sorted(known))}."
        )
