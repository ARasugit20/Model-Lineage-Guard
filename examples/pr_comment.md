## Model Lineage Guard

Scanned `urn:li:mlModel:(urn:li:dataPlatform:demo,credit_risk_v3,PROD)` with 11 finding(s): 2 critical, 7 high, 2 medium, 0 low.

Full report: `report.html`
Write-back: dry-run

| Severity | Check | Entity | Finding |
| --- | --- | --- | --- |
| critical | pii_exposure | `urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)` | PII flows into model lineage without an approved exception |
| critical | pii_exposure | `urn:li:mlFeatureTable:(urn:li:dataPlatform:demo,user_risk_features)` | PII flows into model lineage without an approved exception |
| high | schema_drift | `urn:li:mlFeatureTable:(urn:li:dataPlatform:demo,user_risk_features)` | Upstream schema changed after feature computation |
| high | pii_column_classification | `urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)` | Heuristic PII column classification matched |
| high | stale_dataset | `urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)` | Upstream dataset is stale for its declared cadence |
| high | freshness_sla | `urn:li:dataset:(urn:li:dataPlatform:demo,dashboard.risk_ops,PROD)` | Dataset exceeded freshness SLA |
| high | feature_leakage_risk | `urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)` | Feature may use post-outcome information |
| high | feature_leakage_risk | `urn:li:mlFeature:(user_risk_features,chargeback_resolved_at)` | Feature may use post-outcome information |
| high | model_performance_regression | `urn:li:mlModel:(urn:li:dataPlatform:demo,credit_risk_v3,PROD)` | Model performance regressed below baseline |
| medium | missing_owner | `urn:li:mlFeatureTable:(urn:li:dataPlatform:demo,user_risk_features)` | Lineage entity has no registered owner |
| medium | deployment_config_drift | `urn:li:mlModelDeployment:(urn:li:dataPlatform:demo,credit_risk_prod,PROD)` | Deployment config drift detected |
