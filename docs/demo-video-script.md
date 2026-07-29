# Demo Video Script

Target length: under 3 minutes. Times are cumulative.

**0:00–0:20 — The problem.** "Production ML failures rarely start in the
model. A schema changes upstream, a PII column joins the feature set, a
table goes stale. Every one of those facts is in DataHub — but nothing
connects them. Model Lineage Guard is an agent that does."

**0:20–0:50 — The scan.** Terminal: run
`mlguard scan 'urn:li:mlModel:(urn:li:dataPlatform:demo,credit_risk_v3,PROD)' --out out/demo --write-back dry-run`
against seeded DataHub lineage. Point at the severity-colored findings
as they print: 2 critical PII exposures, schema drift, feature leakage.

**0:50–1:30 — The report.** Open `report.html`. Start on the lineage
graph: "red nodes are where risk enters the lineage." Hover a node to
show its findings. Filter to critical only. Expand one finding's
Evidence block. Mention it works fully offline — no CDN, no internet.

**1:30–2:00 — The CI gate.** Terminal: rerun with `--fail-on high`,
show exit code 3. Flash the GitHub Action YAML: "this blocks a pull
request the moment lineage risk appears — the report uploads as a build
artifact either way."

**2:00–2:35 — Safe write-back.** Open `mcp_dryrun.json`: "these are the
MetadataChangeProposals it would send — risk tags, nothing destructive."
Show `writeback_audit.jsonl` (append-only trail). "Apply mode requires
`--write-back apply --confirm`, and policy excludes anything that needs
human judgment."

**2:35–3:00 — Close.** "DataHub stays the source of truth; the agent
contributes the cross-entity risk analysis no single aspect can see —
and writes what it finds back into DataHub, so every other agent and
human inherits it. Repo, examples, and a one-command demo are linked
below."

Recording notes: 1600×900 window, dark terminal theme to match the
report, `make demo-offline` beforehand so artifacts exist even if Docker
misbehaves on the day.
