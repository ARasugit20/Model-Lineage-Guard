"""Tests for heuristic PII column classification."""

from __future__ import annotations

from typing import Any

from app.checks.pii_column_classification import PiiColumnClassificationCheck

RAW_URN = "urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)"


def test_pii_column_classification_matches_name_and_sample(risky_context: dict[str, Any]) -> None:
    risky_context["entities"][RAW_URN]["schema"].append(
        {
            "fieldPath": "customer_ssn",
            "nativeDataType": "string",
            "description": "Tax identifier",
            "sampleValues": ["123-45-6789"],
        }
    )

    findings = PiiColumnClassificationCheck().run(risky_context)

    assert findings
    matched = findings[0].evidence["matched_columns"]
    assert any(column["column"] == "customer_ssn" for column in matched)
    assert findings[0].evidence["classification_method"] == "heuristic_regex_keyword"


def test_pii_column_classification_clean_when_no_heuristic_match(
    clean_context: dict[str, Any],
) -> None:
    assert PiiColumnClassificationCheck().run(clean_context) == []
