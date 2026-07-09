import pytest

from geomcp_python.registry import ToolRegistry
from geomcp_python.spatial_index.geohash_tools import (
    GEOHASH_DECODE_NAME,
    GEOHASH_ENCODE_NAME,
    GEOHASH_NEIGHBORS_NAME,
    register_geohash_tools,
)


def _registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_geohash_tools(registry)
    return registry


def test_geohash_encode_tool():
    result = _registry().execute(GEOHASH_ENCODE_NAME, {"lat": 42.6, "lng": -5.6, "precision": 5})

    assert result.text == "Geohash: ezs42"
    assert result.data == {"geohash": "ezs42", "lat": 42.6, "lng": -5.6, "precision": 5}


def test_geohash_decode_tool():
    result = _registry().execute(GEOHASH_DECODE_NAME, {"geohash": "ezs42"})

    assert result.data["geohash"] == "ezs42"
    assert result.data["bbox"] == pytest.approx([-5.625, 42.5830078125, -5.5810546875, 42.626953125])
    assert result.data["lat"] == pytest.approx(42.60498046875)
    assert result.data["lng"] == pytest.approx(-5.60302734375)


def test_geohash_neighbors_tool():
    result = _registry().execute(GEOHASH_NEIGHBORS_NAME, {"geohash": "ezs42"})

    assert result.data["neighbors"]["n"] == "ezs48"
    assert len(result.data["neighbors"]) == 8


def test_register_geohash_tools_lists_three_tools():
    names = {t.name for t in _registry().list_tools()}

    assert names == {GEOHASH_ENCODE_NAME, GEOHASH_DECODE_NAME, GEOHASH_NEIGHBORS_NAME}
