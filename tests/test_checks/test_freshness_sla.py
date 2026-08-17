"""Tests for the freshness SLA risk check."""

from __future__ import annotations

from typing import Any

from app.checks.freshness_sla import FreshnessSlaCheck

RAW_URN = "urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)"


def test_freshness_sla_flags_stale_table(risky_context: dict[str, Any]) -> None:
    risky_context["entities"][RAW_URN]["dataset"]["customProperties"][
        "mlguard.last_updated_at"
    ] = "2026-06-01T00:00:00Z"
    findings = FreshnessSlaCheck().run(
        {**risky_context, "_check_params": {"freshness_sla": {"max_age_hours": 168}}}
    )

    assert findings
    assert findings[0].check_name == "freshness_sla"


def test_freshness_sla_respects_configured_window(clean_context: dict[str, Any]) -> None:
    assert (
        FreshnessSlaCheck().run(
            {**clean_context, "_check_params": {"freshness_sla": {"max_age_hours": 168}}}
        )
        == []
    )
