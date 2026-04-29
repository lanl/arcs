"""Sanity checks on the connector interface and the legacy adapter."""

from __future__ import annotations

from arcs.data.connectors.base import BaseConnector, LegacyClassmethodAdapter
from tests.conftest import FakeConnector


def test_fake_connector_satisfies_interface() -> None:
    connector: BaseConnector = FakeConnector()
    connector.set_collection("x")
    assert connector.list_collections() == ["test-collection"]
    assert connector.vector_search("q", n_results=2)["documents"] == [[]]


def test_legacy_adapter_forwards_calls() -> None:
    instance = FakeConnector(documents=['{"id": 1}'])
    Legacy = LegacyClassmethodAdapter.wrap(instance)
    assert Legacy.listCollections() == ["test-collection"]
    Legacy.setCollection("c")
    assert Legacy.vectorSearch("q", 1)["ids"] == [["1"]]
