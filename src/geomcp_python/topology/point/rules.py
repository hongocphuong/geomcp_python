from __future__ import annotations

from shapely.geometry import Point

from geomcp_python.common.geo_math import METER_TO_DEG, point_distance_meters, read_tolerance
from geomcp_python.common.geojson_utils import get_feature_id
from geomcp_python.common.topology_result import build_topology_result, make_error_entry
from geomcp_python.registry import ToolResult
from geomcp_python.topology.common import build_strtree, parse_line_parts, parse_point_entries

RULE_MUST_BE_DISJOINT = "topologyPointMustBeDisjoint"
RULE_MUST_COINCIDE_WITH = "topologyPointMustCoincideWith"
RULE_MUST_BE_COVERED_BY_LINE = "topologyPointMustBeCoveredByLine"
RULE_MUST_BE_COVERED_BY_ENDPOINT_OF = "topologyPointMustBeCoveredByEndpointOf"


def point_must_be_disjoint(arguments: dict) -> ToolResult:
    tolerance_m = read_tolerance(arguments)
    tolerance_deg = tolerance_m * METER_TO_DEG
    points = parse_point_entries(arguments["sourceFeatures"])

    if not points:
        return ToolResult(
            text="No point features found. Topology check passed (empty set).",
            data=build_topology_result([]),
        )

    tree = build_strtree([entry.point for entry in points])
    errors = []
    flagged = [False] * len(points)

    for i, entry in enumerate(points):
        candidates = tree.query(entry.point, predicate="dwithin", distance=tolerance_deg)
        for j in candidates:
            j = int(j)
            if j <= i:
                continue
            distance = point_distance_meters(entry.point.x, entry.point.y, points[j].point.x, points[j].point.y)
            if distance <= tolerance_m:
                if not flagged[i]:
                    errors.append(make_error_entry(
                        RULE_MUST_BE_DISJOINT, get_feature_id(entry.feature), None,
                        "Must Be Disjoint: point overlaps another point", entry.feature["geometry"],
                    ))
                    flagged[i] = True
                if not flagged[j]:
                    errors.append(make_error_entry(
                        RULE_MUST_BE_DISJOINT, get_feature_id(points[j].feature), None,
                        "Must Be Disjoint: point overlaps another point", points[j].feature["geometry"],
                    ))
                    flagged[j] = True

    count = len(errors)
    text = (
        f"Topology check passed. All {len(points)} points are disjoint." if count == 0
        else f"Topology check failed. {count} of {len(points)} points violate Must Be Disjoint."
    )
    return ToolResult(text=text, data=build_topology_result(errors))


def point_must_coincide_with(arguments: dict) -> ToolResult:
    tolerance_m = read_tolerance(arguments)
    tolerance_deg = tolerance_m * METER_TO_DEG
    points = parse_point_entries(arguments["sourceFeatures"])
    references = parse_point_entries(arguments["targetFeatures"])
    reference_tree = build_strtree([entry.point for entry in references])

    errors = []
    for entry in points:
        candidates = reference_tree.query(entry.point, predicate="dwithin", distance=tolerance_deg)
        coincident = any(
            point_distance_meters(entry.point.x, entry.point.y, references[int(k)].point.x, references[int(k)].point.y) <= tolerance_m
            for k in candidates
        )
        if not coincident:
            errors.append(make_error_entry(
                RULE_MUST_COINCIDE_WITH, get_feature_id(entry.feature), None,
                "Must Coincide With: point has no coincident point in the reference feature class",
                entry.feature["geometry"],
            ))

    count = len(errors)
    text = (
        f"Topology check passed. All {len(points)} points coincide with a reference point." if count == 0
        else f"Topology check failed. {count} of {len(points)} points violate Must Coincide With."
    )
    return ToolResult(text=text, data=build_topology_result(errors))


def point_must_be_covered_by_line(arguments: dict) -> ToolResult:
    tolerance_m = read_tolerance(arguments)
    tolerance_deg = tolerance_m * METER_TO_DEG
    points = parse_point_entries(arguments["sourceFeatures"])
    lines = parse_line_parts(arguments["targetFeatures"])
    line_tree = build_strtree(lines)

    errors = []
    for entry in points:
        covered = len(line_tree.query(entry.point, predicate="dwithin", distance=tolerance_deg)) > 0
        if not covered:
            errors.append(make_error_entry(
                RULE_MUST_BE_COVERED_BY_LINE, get_feature_id(entry.feature), None,
                "Must Be Covered By Line: point is not on any line", entry.feature["geometry"],
            ))

    count = len(errors)
    text = (
        f"Topology check passed. All {len(points)} points are covered by lines." if count == 0
        else f"Topology check failed. {count} of {len(points)} points violate Must Be Covered By Line."
    )
    return ToolResult(text=text, data=build_topology_result(errors))


def point_must_be_covered_by_endpoint_of(arguments: dict) -> ToolResult:
    tolerance_m = read_tolerance(arguments)
    tolerance_deg = tolerance_m * METER_TO_DEG
    points = parse_point_entries(arguments["sourceFeatures"])
    lines = parse_line_parts(arguments["targetFeatures"])

    endpoints = []
    for line in lines:
        coords = list(line.coords)
        if len(coords) < 2:
            continue
        endpoints.append(Point(coords[0]))
        endpoints.append(Point(coords[-1]))
    endpoint_tree = build_strtree(endpoints)

    errors = []
    for entry in points:
        candidates = endpoint_tree.query(entry.point, predicate="dwithin", distance=tolerance_deg)
        covered = any(
            point_distance_meters(entry.point.x, entry.point.y, endpoints[int(k)].x, endpoints[int(k)].y) <= tolerance_m
            for k in candidates
        )
        if not covered:
            errors.append(make_error_entry(
                RULE_MUST_BE_COVERED_BY_ENDPOINT_OF, get_feature_id(entry.feature), None,
                "Must Be Covered By Endpoint Of: point is not at the start or end of any line",
                entry.feature["geometry"],
            ))

    count = len(errors)
    text = (
        f"Topology check passed. All {len(points)} points are covered by line endpoints." if count == 0
        else f"Topology check failed. {count} of {len(points)} points violate Must Be Covered By Endpoint Of."
    )
    return ToolResult(text=text, data=build_topology_result(errors))
