"""Risk checks for DataHub ML lineage scans."""

from dataclasses import replace
from typing import Any

from app.checks.config import CheckConfig
from app.checks.deployment_config_drift import DeploymentConfigDriftCheck
from app.checks.feature_leakage_risk import FeatureLeakageRiskCheck
from app.checks.freshness_sla import FreshnessSlaCheck
from app.checks.missing_owner import MissingOwnerCheck
from app.checks.model_performance_regression import ModelPerformanceRegressionCheck
from app.checks.pii_column_classification import PiiColumnClassificationCheck
from app.checks.pii_exposure import PiiExposureCheck
from app.checks.schema_drift import SchemaDriftCheck
from app.checks.stale_dataset import StaleDatasetCheck
from app.findings import Finding

DEFAULT_CHECKS = (
    SchemaDriftCheck(),
    PiiExposureCheck(),
    PiiColumnClassificationCheck(),
    StaleDatasetCheck(),
    FreshnessSlaCheck(),
    MissingOwnerCheck(),
    FeatureLeakageRiskCheck(),
    ModelPerformanceRegressionCheck(),
    DeploymentConfigDriftCheck(),
)

KNOWN_CHECK_NAMES = frozenset(check.name for check in DEFAULT_CHECKS)


def run_checks(context: dict[str, Any], config: CheckConfig | None = None) -> list[Finding]:
    """Run the risk checks against a scan context, honoring an optional config."""
    config = config or CheckConfig()
    enriched_context = {**context, "_check_params": config.check_params}
    findings: list[Finding] = []
    for check in DEFAULT_CHECKS:
        if check.name in config.disabled_checks:
            continue
        override = config.severity_overrides.get(check.name)
        for finding in check.run(enriched_context):
            if override is not None and override != finding.severity:
                finding = replace(finding, severity=override)
            findings.append(finding)
    return findings
