"""Verify that applied write-back tags actually landed in DataHub.

Reads the MCP payloads a scan emitted, then queries DataHub for each
targeted entity and asserts the risk tag is present on the live entity.
This closes the loop that a dry-run cannot: it proves the agent wrote
back to the graph, rather than only that it built a valid payload.

Usage:
    python scripts/verify_writeback.py <artifact-dir>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from app.datahub_client import DataHubClient


def expected_tags(artifact_dir: Path) -> dict[str, set[str]]:
    """Return {entity_urn: {tag_urn, ...}} from a scan's MCP preview file."""
    payload_path = artifact_dir / "mcp_dryrun.json"
    if not payload_path.exists():
        raise SystemExit(f"No MCP payload file found at {payload_path}")
    payloads = json.loads(payload_path.read_text(encoding="utf-8"))
    if not payloads:
        raise SystemExit(
            f"{payload_path} contains no write-back payloads; nothing to verify. "
            "Run a scan whose findings qualify for write-back first."
        )

    wanted: dict[str, set[str]] = {}
    for payload in payloads:
        entity_urn = payload.get("entityUrn")
        for tag_urn in _tag_urns(payload.get("aspect")):
            if entity_urn:
                wanted.setdefault(str(entity_urn), set()).add(tag_urn)
    if not wanted:
        raise SystemExit(f"No entity/tag pairs could be read from {payload_path}.")
    return wanted


def _tag_urns(aspect: object) -> list[str]:
    """Return tag URNs from a globalTags aspect.

    Serialized MCPs carry the aspect as a JSON string under "value"; the
    in-memory form is a plain dict. Accept both.
    """
    if isinstance(aspect, dict) and isinstance(aspect.get("value"), str):
        try:
            aspect = json.loads(aspect["value"])
        except json.JSONDecodeError:
            return []
    if not isinstance(aspect, dict):
        return []
    return [
        str(tag["tag"])
        for tag in aspect.get("tags") or []
        if isinstance(tag, dict) and tag.get("tag")
    ]


def main() -> None:
    """Assert every expected risk tag is present on the live DataHub entity."""
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/verify_writeback.py <artifact-dir>")
    artifact_dir = Path(sys.argv[1])
    wanted = expected_tags(artifact_dir)

    client = DataHubClient()
    failures: list[str] = []
    verified = 0
    for entity_urn, tag_urns in sorted(wanted.items()):
        live_tags = set(client.get_tags(entity_urn))
        missing = sorted(tag_urns - live_tags)
        if missing:
            failures.append(
                f"{entity_urn}: expected {', '.join(missing)}; live tags: "
                f"{', '.join(sorted(live_tags)) or '(none)'}"
            )
        else:
            verified += len(tag_urns)
            print(f"  verified {entity_urn}: {', '.join(sorted(tag_urns))}")

    if failures:
        print("Write-back verification FAILED:")
        for failure in failures:
            print(f"  {failure}")
        raise SystemExit(1)
    print(f"Write-back verified: {verified} tag(s) present on {len(wanted)} entity/entities.")


if __name__ == "__main__":
    main()
