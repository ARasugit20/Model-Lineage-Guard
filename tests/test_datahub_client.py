"""Tests for DataHub lineage traversal behavior."""

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from datahub.configuration.common import OperationalError
from requests.exceptions import HTTPError

from app.datahub_client import DataHubClient, DataHubSettings


class FakeRelated:
    """Minimal DataHub related entity object."""

    def __init__(self, urn: str) -> None:
        self.urn = urn
        self.type = "dataset"
        self.relationship = "DownstreamOf"


class FakeGraph:
    """Mock graph with a cycle and a wide node."""

    def __init__(self) -> None:
        self.calls = 0

    def get_related_entities(self, entity_urn, relationship_types, direction):
        self.calls += 1
        edges = {
            "root": [FakeRelated("a"), FakeRelated("b"), FakeRelated("c")],
            "a": [FakeRelated("root")],
            "b": [FakeRelated("leaf")],
            "c": [],
            "leaf": [],
        }
        return edges.get(entity_urn, [])

    def get_aspect(self, urn, aspect_type):
        # No lineage aspects, so the aspect fallback contributes no edges.
        del urn, aspect_type
        return None


class FakeEntityGraph:
    """Mock graph that records semityped entity fetch calls."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str]]] = []

    def get_entity_semityped(self, urn: str, aspects: list[str]) -> dict[str, Any]:
        self.calls.append((urn, aspects))
        return {}


@dataclass
class FakeRelationship:
    relationship_type: str
    source_urn: str
    source_entity_type: str
    destination_urn: str
    destination_entity_type: str


@dataclass
class FakeScrollResult:
    scroll_id: str | None
    relationships: list[FakeRelationship]


class FakeScrollGraph:
    """Mock graph that records paginated lineage scroll calls."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def scroll_lineage(self, **kwargs: Any) -> FakeScrollResult:
        self.calls.append(kwargs)
        first_page = [
            FakeRelationship("DownstreamOf", "raw", "dataset", "model", "mlModel"),
            FakeRelationship("DownstreamOf", "features", "mlFeatureTable", "model", "mlModel"),
        ]
        second_page = [
            FakeRelationship("DownstreamOf", "audit", "dataset", "model", "mlModel"),
        ]
        if kwargs.get("scroll_id") == "next":
            return FakeScrollResult(None, second_page)
        return FakeScrollResult("next", first_page)


def test_walk_lineage_handles_cycles_and_breadth_limit() -> None:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    client.graph = FakeGraph()

    edges = client._walk_lineage("root", "upstream", max_depth=3, max_breadth=2)

    assert [edge["urn"] for edge in edges][:2] == ["a", "b"]
    assert len(edges) == 4
    assert client.graph.calls == 4


def test_walk_lineage_reuses_cached_direct_edges() -> None:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    calls: list[str] = []

    def get_lineage(
        urn: str,
        direction: str = "upstream",
        *,
        max_breadth: int = 100,
    ) -> list[dict[str, Any]]:
        del direction, max_breadth
        calls.append(urn)
        return [{"urn": f"{urn}-leaf"}]

    cache: dict[tuple[str, str], list[dict[str, Any]]] = {}
    client.get_lineage = get_lineage

    first = client._walk_lineage("root", "upstream", 1, 100, lineage_cache=cache)
    second = client._walk_lineage("root", "upstream", 1, 100, lineage_cache=cache)

    assert first == second
    assert calls == ["root"]


def test_get_lineage_uses_scroll_pagination_and_breadth_limit() -> None:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    client.graph = FakeScrollGraph()

    edges = client.get_lineage("model", "upstream", max_breadth=3)

    assert [edge["urn"] for edge in edges] == ["raw", "features", "audit"]
    assert [call["count"] for call in client.graph.calls] == [3, 1]
    assert client.graph.calls[0]["destination_urns"] == ["model"]


class FakeScrollUnsupportedGraph:
    """Mock graph whose scroll endpoint 404s, like older quickstart GMS builds."""

    def __init__(self, error: Exception) -> None:
        self.error = error
        self.scroll_calls = 0
        self.related_calls = 0

    def scroll_lineage(self, **kwargs: Any) -> None:
        del kwargs
        self.scroll_calls += 1
        raise self.error

    def get_related_entities(self, entity_urn, relationship_types, direction):
        del entity_urn, relationship_types, direction
        self.related_calls += 1
        return [FakeRelated("raw")]


def _assert_falls_back_after_single_probe(error: Exception) -> None:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=3)
    client.graph = FakeScrollUnsupportedGraph(error)

    first = client.get_lineage("model", "upstream", max_breadth=10)
    second = client.get_lineage("model", "downstream", max_breadth=10)

    assert [edge["urn"] for edge in first] == ["raw"]
    assert [edge["urn"] for edge in second] == ["raw"]
    # The 404 is deterministic: probed once without retries, then remembered.
    assert client.graph.scroll_calls == 1
    assert client.graph.related_calls == 2


def test_get_lineage_falls_back_on_raw_http_404() -> None:
    _assert_falls_back_after_single_probe(
        HTTPError("404 Client Error", response=SimpleNamespace(status_code=404))
    )


def test_get_lineage_falls_back_on_wrapped_operational_404() -> None:
    # The SDK wraps restli HTTP errors: OperationalError(msg, {'status': 404, ...}).
    _assert_falls_back_after_single_probe(
        OperationalError(
            "Unable to get metadata from DataHub",
            {"status": 404, "error": "Not Found", "path": "/openapi/v3/lineage/scroll"},
        )
    )


def test_list_ml_models_prefers_agent_context_kit_search(monkeypatch) -> None:
    from contextlib import nullcontext

    from datahub_agent_context import mcp_tools

    calls: list[dict[str, Any]] = []

    def fake_search(**kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return {"searchResults": [{"entity": {"urn": "urn:li:mlModel:(demo,credit,PROD)"}}]}

    monkeypatch.setattr(mcp_tools, "search", fake_search)
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    client.context = nullcontext()

    models = client.list_ml_models()

    assert models == ["urn:li:mlModel:(demo,credit,PROD)"]
    assert calls[0]["filter"] == "entity_type = mlModel"


def test_list_ml_models_falls_back_to_graph_search(monkeypatch) -> None:
    from datahub_agent_context import mcp_tools

    def broken_search(**kwargs: Any) -> dict[str, Any]:
        del kwargs
        raise RuntimeError("context kit not available")

    monkeypatch.setattr(mcp_tools, "search", broken_search)

    class FakeSearchGraph:
        def get_search_results(self, entity: str, start: int, count: int) -> dict[str, Any]:
            del entity, start, count
            return {"entities": [{"entity": "urn:li:mlModel:(demo,fallback,PROD)"}]}

    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    client.graph = FakeSearchGraph()

    assert client.list_ml_models() == ["urn:li:mlModel:(demo,fallback,PROD)"]


MODEL_URN = "urn:li:mlModel:(urn:li:dataPlatform:demo,credit_risk_v3,PROD)"
FEATURE_TABLE_URN = "urn:li:mlFeatureTable:(urn:li:dataPlatform:demo,user_risk_features)"
FEATURE_URN = "urn:li:mlFeature:(user_risk_features,chargeback_resolved_at)"
RAW_URN = "urn:li:dataset:(urn:li:dataPlatform:demo,raw_transactions,PROD)"


class FakeAspect:
    """Aspect stub exposing to_obj(), like the DataHub schema classes."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def to_obj(self) -> dict[str, Any]:
        return self._payload


class FakeEmptyIndexGraph:
    """Mock graph whose relationship index is empty, as on a fresh instance.

    Aspects mirror how the demo seeds ML lineage: models point at features,
    feature tables contain features, and features derive from datasets.
    """

    def __init__(self) -> None:
        self.related_calls = 0

    def get_related_entities(self, entity_urn, relationship_types, direction):
        del entity_urn, relationship_types, direction
        self.related_calls += 1
        return []

    def get_aspect(self, urn: str, aspect_type: Any) -> Any:
        aspects = {
            MODEL_URN: {"mlFeatures": [FEATURE_URN]},
            FEATURE_TABLE_URN: {"mlFeatures": [FEATURE_URN]},
            FEATURE_URN: {"sources": [RAW_URN]},
        }
        payload = aspects.get(urn)
        return FakeAspect(payload) if payload else None


def _client_with_empty_index() -> DataHubClient:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    client.graph = FakeEmptyIndexGraph()
    return client


def test_model_upstream_resolves_features_from_aspect() -> None:
    client = _client_with_empty_index()

    edges = client.get_lineage(MODEL_URN, "upstream", max_breadth=10)

    assert [edge["urn"] for edge in edges] == [FEATURE_URN]
    assert edges[0]["source"] == "entity_aspect"


def test_feature_upstream_resolves_source_datasets_from_aspect() -> None:
    client = _client_with_empty_index()

    edges = client.get_lineage(FEATURE_URN, "upstream", max_breadth=10)

    assert [edge["urn"] for edge in edges] == [RAW_URN]


def test_feature_table_upstream_resolves_features_from_aspect() -> None:
    client = _client_with_empty_index()

    edges = client.get_lineage(FEATURE_TABLE_URN, "upstream", max_breadth=10)

    assert [edge["urn"] for edge in edges] == [FEATURE_URN]


def test_walk_reaches_training_data_through_ml_aspects() -> None:
    """The full model -> feature -> dataset path resolves without the index."""
    client = _client_with_empty_index()

    edges = client._walk_lineage(MODEL_URN, "upstream", max_depth=4, max_breadth=10)

    assert {edge["urn"] for edge in edges} == {FEATURE_URN, RAW_URN}


def test_dataset_upstream_still_uses_upstream_lineage_aspect() -> None:
    client = _client_with_empty_index()
    client.get_upstream_lineage = lambda urn: {  # type: ignore[method-assign]
        "upstreams": [{"dataset": RAW_URN, "type": "TRANSFORMED"}]
    }

    edges = client.get_lineage("urn:li:dataset:(demo,dashboard,PROD)", "upstream", max_breadth=10)

    assert [edge["urn"] for edge in edges] == [RAW_URN]


def test_upstream_aspect_fallback_respects_breadth_limit() -> None:
    client = _client_with_empty_index()
    client.graph.get_aspect = lambda urn, aspect_type: FakeAspect(  # type: ignore[method-assign]
        {"mlFeatures": [f"urn:li:mlFeature:(t,f{i})" for i in range(5)]}
    )

    edges = client.get_lineage(MODEL_URN, "upstream", max_breadth=2)

    assert len(edges) == 2


def test_downstream_does_not_use_upstream_aspect_fallback() -> None:
    client = _client_with_empty_index()

    edges = client.get_lineage(MODEL_URN, "downstream", max_breadth=10)

    assert edges == []


def test_index_edges_win_over_aspect_fallback() -> None:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    client.graph = FakeGraph()
    called = False

    def _unexpected(urn: str) -> dict[str, Any]:
        nonlocal called
        called = True
        return {}

    client.get_upstream_lineage = _unexpected  # type: ignore[method-assign]

    edges = client.get_lineage("root", "upstream", max_breadth=10)

    assert [edge["urn"] for edge in edges] == ["a", "b", "c"]
    assert not called


def test_describe_entity_fetches_all_aspects_in_one_graph_call() -> None:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    client.graph = FakeEntityGraph()

    description = client.describe_entity("urn:li:dataset:(demo,raw,PROD)")

    assert description["urn"] == "urn:li:dataset:(demo,raw,PROD)"
    assert len(client.graph.calls) == 1
    called_urn, aspects = client.graph.calls[0]
    assert called_urn == "urn:li:dataset:(demo,raw,PROD)"
    assert "schemaMetadata" in aspects
    assert "ownership" in aspects


def test_scan_context_describes_each_unique_urn_once() -> None:
    client = object.__new__(DataHubClient)
    client.settings = DataHubSettings(gms_host="http://example", retry_attempts=1)
    describe_calls: list[str] = []

    def walk_lineage(
        urn: str,
        direction: str,
        max_depth: int,
        max_breadth: int,
        lineage_cache: dict[tuple[str, str], list[dict[str, Any]]] | None = None,
    ) -> list[dict[str, Any]]:
        del urn, max_depth, max_breadth, lineage_cache
        if direction == "upstream":
            return [
                {"urn": "urn:li:dataset:(demo,raw,PROD)", "source_urn": "root", "depth": 1},
                {"urn": "urn:li:dataset:(demo,raw,PROD)", "source_urn": "root", "depth": 1},
            ]
        return [
            {"urn": "urn:li:dataset:(demo,scored,PROD)", "source_urn": "root", "depth": 1},
            {"urn": "urn:li:dataset:(demo,raw,PROD)", "source_urn": "root", "depth": 1},
        ]

    def describe_entity(urn: str) -> dict[str, Any]:
        describe_calls.append(urn)
        return {"urn": urn}

    client._walk_lineage = walk_lineage
    client.get_upstream_lineage = lambda urn: {}
    client.describe_entity = describe_entity

    context = client.scan_context("urn:li:mlModel:(demo,credit_risk,PROD)")

    assert sorted(context["entities"]) == sorted(
        [
            "urn:li:dataset:(demo,raw,PROD)",
            "urn:li:dataset:(demo,scored,PROD)",
            "urn:li:mlModel:(demo,credit_risk,PROD)",
        ]
    )
    assert sorted(describe_calls) == sorted(context["entities"])
