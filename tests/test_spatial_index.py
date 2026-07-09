def test_tools_list_includes_geohash_tools(server_session):
    response = server_session.list_tools()

    names = {tool["name"] for tool in response["result"]["tools"]}
    assert {"geohashEncode", "geohashDecode", "geohashNeighbors"} <= names


def test_geohash_encode_round_trip(server_session):
    response = server_session.call_tool(
        "geohashEncode", {"lat": 42.6, "lng": -5.6, "precision": 5}
    )

    result = response["result"]
    assert result["isError"] is False
    assert result["content"][0]["text"] == "Geohash: ezs42"
    assert result["structuredContent"]["geohash"] == "ezs42"


def test_geohash_decode_round_trip(server_session):
    response = server_session.call_tool("geohashDecode", {"geohash": "ezs42"})

    result = response["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["bbox"] == [
        -5.625, 42.5830078125, -5.5810546875, 42.626953125,
    ]


def test_geohash_neighbors_round_trip(server_session):
    response = server_session.call_tool("geohashNeighbors", {"geohash": "ezs42"})

    result = response["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["neighbors"]["n"] == "ezs48"


def test_unknown_tool_returns_is_error(server_session):
    response = server_session.call_tool("noSuchTool", {})

    result = response["result"]
    assert result["isError"] is True
    assert "Unknown tool" in result["content"][0]["text"]
