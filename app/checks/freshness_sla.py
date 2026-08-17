"""Flag datasets that exceed a configurable freshness SLA window."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.checks.base import Check, check_param, entity_properties, lineage_entities_by_type
from app.findings import Finding, Severity


class FreshnessSlaCheck(Check):
    """Flag tables whose last update is older than a governance freshness SLA."""

    name = "freshness_sla"
    severity = Severity.HIGH

    def run(self, context: dict[str, Any]) -> list[Finding]:
        scan_time = _parse_time(context.get("scan_started_at")) or datetime.now(UTC)
        max_age_hours = float(check_param(context, self.name, "max_age_hours", 168))
        findings: list[Finding] = []

        for urn, entity in lineage_entities_by_type(context, "dataset").items():
            props = entity_properties(entity)
            last_updated = _parse_time(
                props.get("mlguard.last_updated_at") or props.get("mlguard.last_refreshed_at")
            )
            if not last_updated:
                continue

            age_hours = (scan_time - last_updated).total_seconds() / 3600
            if age_hours <= max_age_hours:
                continue

            findings.append(
                Finding(
                    check_name=self.name,
                    severity=self.severity,
                    title="Dataset exceeded freshness SLA",
                    explanation=(
                        f"{urn} was last updated {age_hours:.1f} hours before the scan, "
                        f"exceeding the configured freshness SLA of {max_age_hours:.1f} hours."
                    ),
                    evidence={
                        "entity_urn": urn,
                        "last_updated_at": props.get("mlguard.last_updated_at")
                        or props.get("mlguard.last_refreshed_at"),
                        "max_age_hours": max_age_hours,
                        "observed_age_hours": round(age_hours, 2),
                    },
                    entity_urn=urn,
                    remediation=(
                        "Refresh the dataset on schedule or update the freshness SLA "
                        "if the governance window has changed."
                    ),
                )
            )
        return findings


def _parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)
