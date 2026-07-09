from shapely.geometry import Point

from geomcp_python.topology.common import build_strtree, parse_line_parts, parse_point_entries, parse_polygon_parts


def test_parse_point_entries_extracts_points():
    features = [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [106.7, 10.8]}, "properties": {"id": "P1"}},
    ]
    entries = parse_point_entries(features)
    assert len(entries) == 1
    assert entries[0].point.x == 106.7
    assert entries[0].point.y == 10.8
    assert entries[0].feature is features[0]


def test_parse_point_entries_skips_non_point_geometry():
    features = [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}, "properties": {}},
    ]
    assert parse_point_entries(features) == []


def test_parse_point_entries_skips_non_feature_entries():
    features = [{"type": "Point", "coordinates": [0, 0]}]
    assert parse_point_entries(features) == []


def test_parse_line_parts_handles_linestring():
    features = [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}, "properties": {}},
    ]
    parts = parse_line_parts(features)
    assert len(parts) == 1
    assert list(parts[0].coords) == [(0.0, 0.0), (1.0, 1.0)]


def test_parse_line_parts_expands_multilinestring_into_one_part_per_line():
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "MultiLineString", "coordinates": [[[0, 0], [1, 1]], [[2, 2], [3, 3]]]},
            "properties": {},
        },
    ]
    parts = parse_line_parts(features)
    assert len(parts) == 2


def test_parse_polygon_parts_handles_polygon():
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]]},
            "properties": {},
        },
    ]
    parts = parse_polygon_parts(features)
    assert len(parts) == 1
    assert parts[0].contains(Point(0.5, 0.5))


def test_parse_polygon_parts_expands_multipolygon_into_one_entry_per_polygon():
    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "MultiPolygon",
                "coordinates": [
                    [[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]],
                    [[[2, 2], [2, 3], [3, 3], [3, 2], [2, 2]]],
                ],
            },
            "properties": {},
        },
    ]
    parts = parse_polygon_parts(features)
    assert len(parts) == 2


def test_build_strtree_supports_dwithin_query():
    tree = build_strtree([Point(0, 0), Point(10, 10)])
    result = tree.query(Point(0, 0), predicate="dwithin", distance=0.001)
    assert list(result) == [0]


def test_build_strtree_handles_empty_list():
    tree = build_strtree([])
    result = tree.query(Point(0, 0), predicate="dwithin", distance=0.001)
    assert len(result) == 0
