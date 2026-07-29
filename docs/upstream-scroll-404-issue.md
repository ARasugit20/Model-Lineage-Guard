# Draft upstream issue for acryl-datahub

Ready to file at https://github.com/datahub-project/datahub/issues (or
the SDK repo, per maintainer guidance). Filing it yourself keeps the
contribution attributable to you.

---

**Title:** SDK `scroll_lineage` 404s against quickstart GMS builds that
lack `/openapi/v3/lineage/scroll`

**Body:**

The Python SDK exposes `DataHubGraph.scroll_lineage`, which POSTs to
`{gms}/openapi/v3/lineage/scroll`. DataHub server builds installed via
`datahub docker quickstart` (as of July 2026 CI images) do not serve
that route, so every call fails:

```
OperationalError: ('Unable to get metadata from DataHub',
  {'status': 404, 'error': 'Not Found', 'path': '/openapi/v3/lineage/scroll'})
```

Two aspects make this hard to handle downstream:

1. There is no capability probe — `hasattr(graph, "scroll_lineage")`
   is true even when the server cannot serve it, so clients only find
   out via a runtime 404.
2. The underlying `requests.HTTPError` is re-raised as
   `OperationalError` from `_send_restli_request`, so callers matching
   on `HTTPError` (or checking `response.status_code`) miss it; the
   status code is only available via `exc.info["status"]` or the
   `__cause__` chain.

Suggestions (either would help):

- Have `scroll_lineage` fall back to the relationships API when the
  server responds 404, or expose a documented server-capability check.
- Preserve the HTTP status on `OperationalError` in a typed field so
  clients can branch on it without parsing `info`.

Reproduction: install the current `acryl-datahub` SDK, run
`datahub docker quickstart`, then call
`graph.scroll_lineage(relationship_types=["DownstreamOf"], destination_urns=[urn], count=10)`.

Downstream workaround for reference:
https://github.com/ARasugit20/Model-Lineage-Guard/blob/main/app/datahub_client.py
(probe once, remember `_scroll_endpoint_supported`, fall back to
`get_related_entities`).
