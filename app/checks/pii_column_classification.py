"""Heuristic PII column classification from names and sample values."""

from __future__ import annotations

import re
from typing import Any

from app.checks.base import Check, check_param, contains_token, lineage_entities_by_type
from app.findings import Finding, Severity

_DEFAULT_NAME_PATTERNS = (
    r".*ssn.*",
    r".*social[_-]?security.*",
    r".*email.*",
    r".*e[_-]?mail.*",
    r".*phone.*",
    r".*mobile.*",
    r".*dob.*",
    r".*date[_-]?of[_-]?birth.*",
    r".*birth[_-]?date.*",
    r".*passport.*",
    r".*credit[_-]?card.*",
    r".*card[_-]?number.*",
    r".*account[_-]?number.*",
)

_DEFAULT_VALUE_PATTERNS = (
    r"\b\d{3}-\d{2}-\d{4}\b",  # SSN-like
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",  # email-like
    r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",  # phone-like
)


class PiiColumnClassificationCheck(Check):
    """Heuristic PII classification from column names or sample values (not ML-based)."""

    name = "pii_column_classification"
    severity = Severity.HIGH

    def run(self, context: dict[str, Any]) -> list[Finding]:
        name_patterns = _compile_patterns(
            check_param(context, self.name, "name_patterns", list(_DEFAULT_NAME_PATTERNS))
        )
        value_patterns = _compile_patterns(
            check_param(context, self.name, "value_patterns", list(_DEFAULT_VALUE_PATTERNS))
        )
        keyword_hits = check_param(
            context,
            self.name,
            "keywords",
            ["pii", "ssn", "email", "phone", "passport"],
        )

        findings: list[Finding] = []
        for urn, entity in lineage_entities_by_type(
            context,
            "dataset",
            "mlFeatureTable",
            "mlFeature",
        ).items():
            matched_columns: list[dict[str, str]] = []
            for field in entity.get("schema", []) or []:
                field_path = str(field.get("fieldPath", ""))
                description = str(field.get("description", ""))
                sample_values = field.get("sampleValues") or field.get("sample_values") or []

                reasons: list[str] = []
                if any(pattern.search(field_path) for pattern in name_patterns):
                    reasons.append("column_name_heuristic")
                if contains_token(description, *keyword_hits):
                    reasons.append("description_keyword")
                for sample in sample_values:
                    sample_text = str(sample)
                    if any(pattern.search(sample_text) for pattern in value_patterns):
                        reasons.append("sample_value_heuristic")
                        break

                if reasons:
                    matched_columns.append(
                        {
                            "column": field_path,
                            "match_reasons": ",".join(sorted(set(reasons))),
                        }
                    )

            if not matched_columns:
                continue

            findings.append(
                Finding(
                    check_name=self.name,
                    severity=self.severity,
                    title="Heuristic PII column classification matched",
                    explanation=(
                        f"{urn} contains column(s) that match heuristic PII name/value "
                        "patterns. This check is keyword/regex-based, not ML classification."
                    ),
                    evidence={
                        "entity_urn": urn,
                        "matched_columns": matched_columns,
                        "classification_method": "heuristic_regex_keyword",
                    },
                    entity_urn=urn,
                    remediation=(
                        "Review the flagged columns with a data steward. Apply formal "
                        "DataHub tags/glossary terms if PII is confirmed, or rename/redact "
                        "columns that triggered a false positive."
                    ),
                )
            )
        return findings


def _compile_patterns(patterns: list[str]) -> list[re.Pattern[str]]:
    return [re.compile(pattern, re.IGNORECASE) for pattern in patterns]
