"""Validate scan output artifacts in a supplied directory."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    """Validate report and write-back preview artifacts."""
    if len(sys.argv) not in (2, 3):
        raise SystemExit(
            "Usage: python scripts/validate_artifacts.py <artifact-dir> [min-findings]"
        )
    artifact_dir = Path(sys.argv[1])
    min_findings = int(sys.argv[2]) if len(sys.argv) == 3 else 0
    required = ("report.json", "report.html", "mcp_dryrun.json")
    missing = [name for name in required if not (artifact_dir / name).exists()]
    if missing:
        raise SystemExit(f"Missing artifacts in {artifact_dir}: {', '.join(missing)}")
    for name in required:
        if (artifact_dir / name).stat().st_size == 0:
            raise SystemExit(f"Artifact is empty: {artifact_dir / name}")
    report = json.loads((artifact_dir / "report.json").read_text(encoding="utf-8"))
    json.loads((artifact_dir / "mcp_dryrun.json").read_text(encoding="utf-8"))

    # A scan that reaches DataHub but traverses nothing still writes valid,
    # empty artifacts. Requiring findings is what distinguishes "the agent
    # ran" from "the agent worked".
    findings = report.get("findings") or []
    if len(findings) < min_findings:
        lineage = report.get("lineage") or {}
        raise SystemExit(
            f"Expected at least {min_findings} finding(s) in {artifact_dir}, found "
            f"{len(findings)}. Upstream edges: {len(lineage.get('upstream') or [])}, "
            f"downstream edges: {len(lineage.get('downstream') or [])}. "
            "The scan reached DataHub but traversed no lineage."
        )
    print(f"Validated artifacts in {artifact_dir} ({len(findings)} finding(s))")


if __name__ == "__main__":
    main()
