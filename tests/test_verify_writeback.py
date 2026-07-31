"""Tests for the live write-back verification helper."""

import json
from pathlib import Path

import pytest

from scripts.verify_writeback import _tag_urns, expected_tags

SERIALIZED_ASPECT = {
    "value": json.dumps({"tags": [{"tag": "urn:li:tag:risk:pii-exposure"}]}),
    "contentType": "application/json",
}


def test_tag_urns_reads_serialized_aspect() -> None:
    assert _tag_urns(SERIALIZED_ASPECT) == ["urn:li:tag:risk:pii-exposure"]


def test_tag_urns_reads_plain_dict_aspect() -> None:
    aspect = {"tags": [{"tag": "urn:li:tag:risk:schema-drift"}]}

    assert _tag_urns(aspect) == ["urn:li:tag:risk:schema-drift"]


def test_tag_urns_ignores_malformed_aspects() -> None:
    assert _tag_urns(None) == []
    assert _tag_urns({"value": "not-json"}) == []
    assert _tag_urns({"tags": ["bare-string"]}) == []


def test_expected_tags_groups_by_entity(tmp_path: Path) -> None:
    (tmp_path / "mcp_dryrun.json").write_text(
        json.dumps(
            [
                {"entityUrn": "urn:li:dataset:(demo,raw,PROD)", "aspect": SERIALIZED_ASPECT},
                {
                    "entityUrn": "urn:li:dataset:(demo,raw,PROD)",
                    "aspect": {"tags": [{"tag": "urn:li:tag:risk:missing-owner"}]},
                },
            ]
        ),
        encoding="utf-8",
    )

    wanted = expected_tags(tmp_path)

    assert wanted == {
        "urn:li:dataset:(demo,raw,PROD)": {
            "urn:li:tag:risk:pii-exposure",
            "urn:li:tag:risk:missing-owner",
        }
    }


def test_expected_tags_rejects_empty_payload_file(tmp_path: Path) -> None:
    (tmp_path / "mcp_dryrun.json").write_text("[]", encoding="utf-8")

    with pytest.raises(SystemExit, match="no write-back payloads"):
        expected_tags(tmp_path)


def test_expected_tags_rejects_missing_payload_file(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="No MCP payload file"):
        expected_tags(tmp_path)
