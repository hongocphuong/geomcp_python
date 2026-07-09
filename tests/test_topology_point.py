def _point(lon, lat, feature_id):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {"id": feature_id},
    }


def test_tools_list_includes_all_six_point_rules(server_session):
    response = server_session.list_tools()

    names = {tool["name"] for tool in response["result"]["tools"]}
    assert {
        "topologyPointMustBeDisjoint",
        "topologyPointMustCoincideWith",
        "topologyPointMustBeCoveredByLine",
        "topologyPointMustBeCoveredByEndpointOf",
        "topologyPointMustBeCoveredByBoundaryOfPolygon",
        "topologyPointMustBeProperlyInsidePolygon",
    } <= names


def test_must_be_disjoint_round_trip(server_session):
    p1 = _point(106.700000, 10.800000, "P1")
    p2 = _point(106.700001, 10.800001, "P2")

    response = server_session.call_tool(
        "topologyPointMustBeDisjoint", {"sourceFeatures": [p1, p2], "tolerance": 1.0}
    )

    result = response["result"]
    assert result["isError"] is False
    assert result["content"][0]["text"] == "Topology check failed. 2 of 2 points violate Must Be Disjoint."
    assert result["structuredContent"]["valid"] is False
    assert len(result["structuredContent"]["errors"]) == 2


def test_must_coincide_with_round_trip(server_session):
    source = _point(106.700000, 10.800000, "S1")
    reference = _point(106.700001, 10.800001, "R1")

    response = server_session.call_tool(
        "topologyPointMustCoincideWith",
        {"sourceFeatures": [source], "targetFeatures": [reference], "tolerance": 1.0},
    )

    result = response["result"]
    assert result["isError"] is False
    assert result["structuredContent"] == {"valid": True, "errors": []}


def test_must_be_properly_inside_polygon_round_trip(server_session):
    polygon = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[106.70, 10.80], [106.70, 10.81], [106.71, 10.81], [106.71, 10.80], [106.70, 10.80]]],
        },
        "properties": {},
    }
    interior = _point(106.705, 10.805, "INSIDE")
    exterior = _point(106.72, 10.805, "OUTSIDE")

    response = server_session.call_tool(
        "topologyPointMustBeProperlyInsidePolygon",
        {"sourceFeatures": [interior, exterior], "targetFeatures": [polygon], "tolerance": 1.0},
    )

    result = response["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["valid"] is False
    assert result["structuredContent"]["errors"][0]["sourceId"] == "OUTSIDE"


def test_missing_required_field_returns_is_error(server_session):
    response = server_session.call_tool("topologyPointMustCoincideWith", {"sourceFeatures": []})

    result = response["result"]
    assert result["isError"] is True
