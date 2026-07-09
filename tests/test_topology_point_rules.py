from geomcp_python.topology.point.rules import point_must_be_disjoint, point_must_coincide_with, point_must_be_covered_by_line, point_must_be_covered_by_endpoint_of


def _point(lon, lat, feature_id=None):
    properties = {"id": feature_id} if feature_id is not None else {}
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": properties}


def test_must_be_disjoint_flags_both_points_in_an_overlapping_pair():
    p1 = _point(106.700000, 10.800000, "P1")
    p2 = _point(106.700001, 10.800001, "P2")  # ~0.156m from P1
    p3 = _point(106.710000, 10.810000, "P3")  # far away

    result = point_must_be_disjoint({"sourceFeatures": [p1, p2, p3], "tolerance": 1.0})

    assert result.text == "Topology check failed. 2 of 3 points violate Must Be Disjoint."
    assert result.data["valid"] is False
    flagged_ids = {e["sourceId"] for e in result.data["errors"]}
    assert flagged_ids == {"P1", "P2"}
    for error in result.data["errors"]:
        assert error["rule"] == "topologyPointMustBeDisjoint"
        assert error["targetId"] is None


def test_must_be_disjoint_passes_when_all_points_far_apart():
    p1 = _point(106.700000, 10.800000, "P1")
    p3 = _point(106.710000, 10.810000, "P3")

    result = point_must_be_disjoint({"sourceFeatures": [p1, p3], "tolerance": 1.0})

    assert result.text == "Topology check passed. All 2 points are disjoint."
    assert result.data == {"valid": True, "errors": []}


def test_must_be_disjoint_empty_source_is_a_special_pass():
    result = point_must_be_disjoint({"sourceFeatures": [], "tolerance": 1.0})

    assert result.text == "No point features found. Topology check passed (empty set)."
    assert result.data == {"valid": True, "errors": []}


def test_must_coincide_with_flags_source_point_with_no_reference_match():
    source_ok = _point(106.700000, 10.800000, "S1")
    source_bad = _point(106.750000, 10.850000, "S2")
    reference = _point(106.700001, 10.800001, "R1")

    result = point_must_coincide_with({
        "sourceFeatures": [source_ok, source_bad],
        "targetFeatures": [reference],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check failed. 1 of 2 points violate Must Coincide With."
    assert len(result.data["errors"]) == 1
    error = result.data["errors"][0]
    assert error["sourceId"] == "S2"
    assert error["targetId"] is None
    assert error["rule"] == "topologyPointMustCoincideWith"
    assert error["message"] == "Must Coincide With: point has no coincident point in the reference feature class"


def test_must_coincide_with_passes_when_all_sources_have_a_match():
    source = _point(106.700000, 10.800000, "S1")
    reference = _point(106.700001, 10.800001, "R1")

    result = point_must_coincide_with({
        "sourceFeatures": [source],
        "targetFeatures": [reference],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check passed. All 1 points coincide with a reference point."
    assert result.data == {"valid": True, "errors": []}


def _line(coords):
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords}, "properties": {}}


def test_must_be_covered_by_line_flags_point_off_the_line():
    line = _line([[106.700, 10.805], [106.705, 10.805], [106.710, 10.805]])
    point_on_line = _point(106.705, 10.805, "ONLINE")
    point_off_line = _point(106.705, 10.900, "OFFLINE")

    result = point_must_be_covered_by_line({
        "sourceFeatures": [point_on_line, point_off_line],
        "targetFeatures": [line],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check failed. 1 of 2 points violate Must Be Covered By Line."
    assert len(result.data["errors"]) == 1
    assert result.data["errors"][0]["sourceId"] == "OFFLINE"
    assert result.data["errors"][0]["rule"] == "topologyPointMustBeCoveredByLine"


def test_must_be_covered_by_line_passes_for_point_on_line():
    line = _line([[106.700, 10.805], [106.705, 10.805], [106.710, 10.805]])
    point_on_line = _point(106.705, 10.805, "ONLINE")

    result = point_must_be_covered_by_line({
        "sourceFeatures": [point_on_line],
        "targetFeatures": [line],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check passed. All 1 points are covered by lines."
    assert result.data == {"valid": True, "errors": []}


def test_must_be_covered_by_endpoint_of_flags_point_at_line_midpoint():
    line = _line([[106.700, 10.805], [106.705, 10.805], [106.710, 10.805]])
    point_at_endpoint = _point(106.700, 10.805, "ENDPT")
    point_at_midpoint = _point(106.705, 10.805, "MIDPT")

    result = point_must_be_covered_by_endpoint_of({
        "sourceFeatures": [point_at_endpoint, point_at_midpoint],
        "targetFeatures": [line],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check failed. 1 of 2 points violate Must Be Covered By Endpoint Of."
    assert len(result.data["errors"]) == 1
    assert result.data["errors"][0]["sourceId"] == "MIDPT"
    assert result.data["errors"][0]["rule"] == "topologyPointMustBeCoveredByEndpointOf"


def test_must_be_covered_by_endpoint_of_passes_for_point_at_line_end():
    line = _line([[106.700, 10.805], [106.705, 10.805], [106.710, 10.805]])
    point_at_endpoint = _point(106.700, 10.805, "ENDPT")

    result = point_must_be_covered_by_endpoint_of({
        "sourceFeatures": [point_at_endpoint],
        "targetFeatures": [line],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check passed. All 1 points are covered by line endpoints."
    assert result.data == {"valid": True, "errors": []}


from geomcp_python.registry import ToolRegistry
from geomcp_python.topology.point.rules import (
    RULE_MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON,
    RULE_MUST_BE_COVERED_BY_ENDPOINT_OF,
    RULE_MUST_BE_COVERED_BY_LINE,
    RULE_MUST_BE_DISJOINT,
    RULE_MUST_BE_PROPERLY_INSIDE_POLYGON,
    RULE_MUST_COINCIDE_WITH,
    point_must_be_covered_by_boundary_of_polygon,
    point_must_be_properly_inside_polygon,
    register_point_rules,
)


def _polygon(coords_rings):
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": coords_rings}, "properties": {}}


_SQUARE_RING = [[106.70, 10.80], [106.70, 10.81], [106.71, 10.81], [106.71, 10.80], [106.70, 10.80]]


def test_must_be_covered_by_boundary_of_polygon_flags_interior_and_exterior_points():
    polygon = _polygon([_SQUARE_RING])
    interior = _point(106.705, 10.805, "INSIDE")
    boundary = _point(106.70, 10.805, "BOUNDARY")
    exterior = _point(106.72, 10.805, "OUTSIDE")

    result = point_must_be_covered_by_boundary_of_polygon({
        "sourceFeatures": [interior, boundary, exterior],
        "targetFeatures": [polygon],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check failed. 2 of 3 points violate Must Be Covered By Boundary Of Polygon."
    flagged_ids = {e["sourceId"] for e in result.data["errors"]}
    assert flagged_ids == {"INSIDE", "OUTSIDE"}
    for error in result.data["errors"]:
        assert error["rule"] == RULE_MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON


def test_must_be_properly_inside_polygon_flags_boundary_and_exterior_points():
    polygon = _polygon([_SQUARE_RING])
    interior = _point(106.705, 10.805, "INSIDE")
    boundary = _point(106.70, 10.805, "BOUNDARY")
    exterior = _point(106.72, 10.805, "OUTSIDE")

    result = point_must_be_properly_inside_polygon({
        "sourceFeatures": [interior, boundary, exterior],
        "targetFeatures": [polygon],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check failed. 2 of 3 points violate Must Be Properly Inside Polygon."
    flagged_ids = {e["sourceId"] for e in result.data["errors"]}
    assert flagged_ids == {"BOUNDARY", "OUTSIDE"}
    for error in result.data["errors"]:
        assert error["rule"] == RULE_MUST_BE_PROPERLY_INSIDE_POLYGON


def test_must_be_properly_inside_polygon_excludes_points_in_a_hole():
    polygon_with_hole = _polygon([
        _SQUARE_RING,
        [[106.704, 10.804], [106.704, 10.806], [106.706, 10.806], [106.706, 10.804], [106.704, 10.804]],
    ])
    point_in_hole = _point(106.705, 10.805, "INHOLE")

    result = point_must_be_properly_inside_polygon({
        "sourceFeatures": [point_in_hole],
        "targetFeatures": [polygon_with_hole],
        "tolerance": 1.0,
    })

    assert result.text == "Topology check failed. 1 of 1 points violate Must Be Properly Inside Polygon."
    assert result.data["errors"][0]["sourceId"] == "INHOLE"


def test_register_point_rules_registers_all_six_rules():
    registry = ToolRegistry()
    register_point_rules(registry)

    names = {t.name for t in registry.list_tools()}
    assert names == {
        RULE_MUST_BE_DISJOINT,
        RULE_MUST_COINCIDE_WITH,
        RULE_MUST_BE_COVERED_BY_LINE,
        RULE_MUST_BE_COVERED_BY_ENDPOINT_OF,
        RULE_MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON,
        RULE_MUST_BE_PROPERLY_INSIDE_POLYGON,
    }
    for tool in registry.list_tools():
        assert tool.output_schema is not None
