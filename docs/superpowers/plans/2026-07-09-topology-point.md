# geomcp_python Plan 2: TopologyPoint Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the `TopologyPoint` plugin from the C++ `geomcp` project (`D:\2026\geomcp\plugins\TopologyPoint\`) to Python: 6 point-topology validation rules (self-check disjointness, and cross-checks against reference points/lines/polygons), using `shapely` predicates and `pyproj` geodesic distance in place of the C++ project's hand-rolled tolerance algorithms and boost R-tree.

**Architecture:** New `common/` package holds cross-subsystem helpers (`geo_math.py`, `geojson_utils.py`, `topology_result.py`) that every future topology plan (Line, Polygon) will also depend on. New `topology/common.py` provides shapely-based GeoJSON-feature parsing and `STRtree` construction shared across topology rule families. `topology/point/{schemas.py,rules.py}` implement the 6 point rules and register them into the same `ToolRegistry` pattern established in Plan 1, wired into `server.py`'s `build_registry()` alongside the existing geohash tools.

**Tech Stack:** `shapely` 2.x (GEOS predicates + `STRtree` spatial index), `pyproj` (`Geod` for accurate geodesic distance), `jsonschema` (already a transitive dependency of `mcp`, used directly in tests to validate schema shape).

**Reference (do not modify):** `D:\2026\geomcp\plugins\TopologyPoint\` (`TopologyPointRules.cpp`, `TopologyPointSchemas.cpp`, `TopologyCommon.cpp`/`.h`).

---

## IMPORTANT: scope correction vs. the original design doc

The design doc (`docs/superpowers/specs/2026-07-09-topology-spatialindex-design.md`) says TopologyPoint has "9 rules: MustBeDisjoint(+Grid), MustCoincideWith(+Grid), MustBeCoveredByLine, MustBeCoveredByEndpointOf, MustBeProperlyInsidePolygon, MustBeCoveredByBoundaryOfPolygon(+Grid)". **This is incorrect.** Direct inspection of the C++ source (`TopologyPointSchemas.h:29-41`) shows the three "+Grid" variants (`kPointMustBeDisjointGridName`, `kPointMustCoincideWithGridName`, `kPointMustBeCoveredByBoundaryOfPolygonGridName`) are declared but **entirely commented out** — no schema definition, no implementation function, no registration. `RegisterPointRules` (`TopologyPointRules.cpp:287-315`) registers exactly **6 rules**. This plan ports those 6 real rules. The "+Grid" variants do not exist anywhere to port; treat them as out of scope until/unless the C++ side implements them first.

## Architecture decisions (Plan-2-specific, extending Plan 1's table)

All of these were verified by running real code against real GeoJSON fixtures before writing this plan (not guessed).

| Concern | C++ approach | Python approach | Why |
|---|---|---|---|
| Spatial index | `boost::geometry::index::rtree` (R*-tree, branching 16) over degree-approximated expanded bboxes | `shapely.strtree.STRtree` queried with `predicate="dwithin", distance=tolerance_deg` (point-to-point / point-to-line cases) or `predicate="within"` (point-in-polygon-interior case) | `STRtree`'s predicate query does exact GEOS geometry-to-geometry testing on the *candidates* it returns — not just a bbox pre-filter — so for line/polygon-boundary checks a single `dwithin` query IS the final decision, no extra manual loop needed. Verified: `tree.query(pt, predicate="dwithin", distance=d)` returns exactly the entries where `pt.distance(candidate) <= d`. |
| Point-to-point distance (MustBeDisjoint, MustCoincideWith, MustBeCoveredByEndpointOf's final check) | Haversine (spherical) | `pyproj.Geod(ellps="WGS84").inv(...)` (ellipsoidal geodesic) — more accurate than C++'s spherical approximation | These rules need a precise meter distance for the pass/fail decision (not just an approximate index query), so we still do a `dwithin`-based candidate query (cheap, degree-approximate, same `kMeterToDeg`-style constant as C++) *followed by* a precise geodesic distance check — same two-stage pattern as the C++ R-tree code, just with a better final metric. |
| Point-to-line distance (MustBeCoveredByLine) | `PointToSegmentDistanceMeters` per segment (planar projection, exact meters) | `STRtree.query(point, predicate="dwithin", distance=tolerance_deg)` on line geometries directly, no second stage | Simplification: shapely's exact GEOS distance-in-degrees, compared against `tolerance_meters * METER_TO_DEG`, is treated as the whole decision. This is the "shapely predicates instead of hand-rolled tolerance algorithms" trade-off the original design doc explicitly accepts. |
| Point-on-polygon-boundary (MustBeCoveredByBoundaryOfPolygon) | `IsPointOnPolygonBoundary`: per-ring (outer + holes) segment distance | `STRtree` of `polygon.boundary` geometries (shapely's `.boundary` on a `Polygon` already yields exterior + all interior/hole rings as one `MultiLineString`), same `dwithin` query | Same trade-off as above; `.boundary` automatically includes holes, matching C++'s `allRings`. Verified with a polygon-with-hole fixture. |
| Point-properly-inside-polygon (MustBeProperlyInsidePolygon) | `PointInPolygon` (ray casting, outer ring AND NOT in any hole) AND NOT `IsPointOnPolygonBoundary` (tolerance-buffered) | `STRtree.query(point, predicate="within")` to find polygons whose **interior** contains the point (shapely's `within`/`contains` already exclude the boundary exactly, and already exclude holes — verified with a point-in-a-hole fixture, correctly rejected), then an extra `polygon.boundary.distance(point) > tolerance_deg` check on those candidates to reproduce the C++ tolerance buffer around the boundary (not just exact non-equality) | `shapely`'s point-in-polygon already handles holes and boundary-exclusion for free — a real simplification over C++, not just a substitution. The extra boundary-distance check preserves the *tolerance-buffered* boundary exclusion from the C++ semantics (a point 0.0001m from the boundary should still fail, not just a point at distance exactly 0). |
| Output shape parity | `MakeErrorEntry`/`BuildTopologyResult`, `targetId` always `null` in all 6 rules | Same — `make_error_entry`/`build_topology_result` in `common/topology_result.py`, `target_id` parameter always passed `None` from every point rule (matches C++ exactly; no rule ever reports which specific target feature was involved) | Faithful port of a specific, verified C++ behavior (not an oversight to "fix"). |
| Feature parsing | `ParsePointEntries`/`ParseLineEntries`/`ParsePolygonEntries` silently skip non-`Feature` entries and geometry-type mismatches; `MultiLineString`/`MultiPolygon` expand into N independent parts/entries | Same skip-silently behavior; `shapely.geometry.shape()` + `.geoms` iteration for Multi* expansion | Faithful port. |
| `WrapAsFeatureCollection` | Exists in C++ because `ParsePointEntries` etc. expect a full `FeatureCollection` dict | **Omitted.** Python's `parse_point_entries(features: list) -> list[PointEntry]` takes the raw features array directly | The C++ wrapper exists only to satisfy a structural expectation of the shared parsing function; Python's equivalent has no such expectation, so the wrapper step is dead indirection. Confirmed no other consumer needs a `FeatureCollection`-shaped intermediate. |

## Scope note (unchanged from Plan 1)

This is Plan 2 of the ongoing series. Still to come: Plan 3 (TopologyLine, 16 rules), Plan 4 (TopologyPolygon, 10 rules), Plan 5 (SpatialIndex H3), Plan 6 (SpatialIndex S2), Plan 7 (SpatialIndex GeoGrid).

## File Structure

```
geomcp_python/
  pyproject.toml                     # MODIFY: add shapely, pyproj dependencies
  src/geomcp_python/
    server.py                        # MODIFY: wire register_point_rules into build_registry()
    common/
      __init__.py                    # NEW (empty)
      geo_math.py                    # NEW: point_distance_meters, read_tolerance, METER_TO_DEG, DEFAULT_TOLERANCE_METERS
      geojson_utils.py                # NEW: get_feature_id
      topology_result.py              # NEW: make_error_entry, build_topology_result, TOPOLOGY_OUTPUT_SCHEMA
    topology/
      __init__.py                    # NEW (empty)
      common.py                      # NEW: PointEntry, parse_point_entries, parse_line_parts, parse_polygon_parts, build_strtree
      point/
        __init__.py                  # NEW (empty)
        schemas.py                   # NEW: 6 input JSON schemas
        rules.py                     # NEW: 6 rule handlers + register_point_rules
  tests/
    test_geo_math.py                 # NEW
    test_geojson_utils.py            # NEW
    test_topology_result.py          # NEW
    test_topology_common.py          # NEW
    test_topology_point_schemas.py   # NEW
    test_topology_point_rules.py     # NEW
    test_topology_point.py           # NEW: stdio integration tests for all 6 rules
```

`common/` is a new top-level package (not created in Plan 1, which had no topology code yet). Every module in it is written now because Plan 2's point rules already need all three; Plan 3/4 (Line/Polygon) will reuse them unchanged, which is why the design doc places them at this shared level rather than inside `topology/point/`.

---

### Task 1: `common/geo_math.py`

**Files:**
- Modify: `pyproject.toml` (add `shapely`, `pyproj` dependencies)
- Create: `src/geomcp_python/common/__init__.py`
- Create: `src/geomcp_python/common/geo_math.py`
- Test: `tests/test_geo_math.py`

- [ ] **Step 1: Add the new dependencies**

Run: `uv add shapely pyproj`
Expected: `pyproject.toml`'s `[project] dependencies` gains `shapely>=2.1.2` and `pyproj>=3.7.1` (or whatever current resolved versions `uv` picks — accept `uv`'s resolved versions), `uv.lock` is updated, no errors.

- [ ] **Step 2: Create `src/geomcp_python/common/__init__.py`** (empty file)

- [ ] **Step 3: Write the failing tests**

Create `tests/test_geo_math.py`:

```python
import pytest

from geomcp_python.common.geo_math import DEFAULT_TOLERANCE_METERS, METER_TO_DEG, point_distance_meters, read_tolerance


def test_meter_to_deg_matches_equatorial_approximation():
    assert METER_TO_DEG == pytest.approx(1.0 / 111320.0)


def test_point_distance_meters_matches_reference_value():
    # Verified by running pyproj.Geod(ellps="WGS84").inv(...) directly before writing this test.
    distance = point_distance_meters(106.700000, 10.800000, 106.700001, 10.800001)
    assert distance == pytest.approx(0.15554751814308615)


def test_point_distance_meters_zero_for_identical_points():
    assert point_distance_meters(106.7, 10.8, 106.7, 10.8) == pytest.approx(0.0)


def test_read_tolerance_returns_default_when_missing():
    assert read_tolerance({}) == DEFAULT_TOLERANCE_METERS


def test_read_tolerance_returns_explicit_numeric_value():
    assert read_tolerance({"tolerance": 5.0}) == 5.0


def test_read_tolerance_ignores_non_numeric_value():
    assert read_tolerance({"tolerance": "not a number"}) == DEFAULT_TOLERANCE_METERS


def test_read_tolerance_ignores_boolean_value():
    # bool is a subclass of int in Python; a JSON boolean must not be treated as a tolerance.
    assert read_tolerance({"tolerance": True}) == DEFAULT_TOLERANCE_METERS
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `uv run pytest tests/test_geo_math.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.common'`

- [ ] **Step 5: Implement `src/geomcp_python/common/geo_math.py`**

```python
from __future__ import annotations

from pyproj import Geod

METER_TO_DEG = 1.0 / 111320.0
DEFAULT_TOLERANCE_METERS = 0.001

_GEOD = Geod(ellps="WGS84")


def point_distance_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    _, _, distance = _GEOD.inv(lon1, lat1, lon2, lat2)
    return distance


def read_tolerance(arguments: dict) -> float:
    value = arguments.get("tolerance")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return DEFAULT_TOLERANCE_METERS
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `uv run pytest tests/test_geo_math.py -v`
Expected: 7 passed

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml uv.lock src/geomcp_python/common/__init__.py src/geomcp_python/common/geo_math.py tests/test_geo_math.py
git commit -m "feat: add geo_math (geodesic distance, tolerance parsing)"
```

---

### Task 2: `common/geojson_utils.py`

**Files:**
- Create: `src/geomcp_python/common/geojson_utils.py`
- Test: `tests/test_geojson_utils.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_geojson_utils.py`:

```python
from geomcp_python.common.geojson_utils import get_feature_id


def test_get_feature_id_returns_id_when_present():
    feature = {"type": "Feature", "geometry": {}, "properties": {"id": "P1"}}
    assert get_feature_id(feature) == "P1"


def test_get_feature_id_returns_numeric_id():
    feature = {"type": "Feature", "geometry": {}, "properties": {"id": 42}}
    assert get_feature_id(feature) == 42


def test_get_feature_id_returns_none_when_properties_missing():
    feature = {"type": "Feature", "geometry": {}}
    assert get_feature_id(feature) is None


def test_get_feature_id_returns_none_when_properties_null():
    feature = {"type": "Feature", "geometry": {}, "properties": None}
    assert get_feature_id(feature) is None


def test_get_feature_id_returns_none_when_id_missing():
    feature = {"type": "Feature", "geometry": {}, "properties": {"name": "no id here"}}
    assert get_feature_id(feature) is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_geojson_utils.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.common.geojson_utils'`

- [ ] **Step 3: Implement `src/geomcp_python/common/geojson_utils.py`**

```python
from __future__ import annotations


def get_feature_id(feature: dict):
    properties = feature.get("properties")
    if isinstance(properties, dict) and "id" in properties:
        return properties["id"]
    return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_geojson_utils.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/geomcp_python/common/geojson_utils.py tests/test_geojson_utils.py
git commit -m "feat: add geojson_utils.get_feature_id"
```

---

### Task 3: `common/topology_result.py`

**Files:**
- Create: `src/geomcp_python/common/topology_result.py`
- Test: `tests/test_topology_result.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_topology_result.py`:

```python
import jsonschema

from geomcp_python.common.topology_result import TOPOLOGY_OUTPUT_SCHEMA, build_topology_result, make_error_entry


def test_make_error_entry_shape():
    entry = make_error_entry(
        "topologyPointMustBeDisjoint", "P1", None, "Must Be Disjoint: point overlaps another point",
        {"type": "Point", "coordinates": [106.7, 10.8]},
    )
    assert entry == {
        "rule": "topologyPointMustBeDisjoint",
        "sourceId": "P1",
        "targetId": None,
        "message": "Must Be Disjoint: point overlaps another point",
        "geometry": {"type": "Point", "coordinates": [106.7, 10.8]},
    }


def test_build_topology_result_valid_when_no_errors():
    assert build_topology_result([]) == {"valid": True, "errors": []}


def test_build_topology_result_invalid_when_errors_present():
    errors = [make_error_entry("rule", "P1", None, "msg", {"type": "Point", "coordinates": [0, 0]})]
    result = build_topology_result(errors)
    assert result["valid"] is False
    assert result["errors"] == errors


def test_topology_output_schema_is_valid_json_schema():
    jsonschema.Draft7Validator.check_schema(TOPOLOGY_OUTPUT_SCHEMA)


def test_topology_output_schema_validates_a_real_result():
    result = build_topology_result([
        make_error_entry("rule", "P1", None, "msg", {"type": "Point", "coordinates": [0, 0]})
    ])
    jsonschema.validate(result, TOPOLOGY_OUTPUT_SCHEMA)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_topology_result.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.common.topology_result'`

- [ ] **Step 3: Implement `src/geomcp_python/common/topology_result.py`**

```python
from __future__ import annotations

TOPOLOGY_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "valid": {"type": "boolean"},
        "errors": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rule": {"type": "string"},
                    "sourceId": {"type": ["string", "number"]},
                    "targetId": {"type": ["string", "number", "null"]},
                    "message": {"type": "string"},
                    "geometry": {"type": "object", "description": "GeoJSON geometry representing error location"},
                },
            },
        },
    },
}


def make_error_entry(rule: str, source_id, target_id, message: str, geometry: dict) -> dict:
    return {
        "rule": rule,
        "sourceId": source_id,
        "targetId": target_id,
        "message": message,
        "geometry": geometry,
    }


def build_topology_result(errors: list) -> dict:
    return {"valid": len(errors) == 0, "errors": errors}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_topology_result.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/geomcp_python/common/topology_result.py tests/test_topology_result.py
git commit -m "feat: add topology_result (error entries, output schema)"
```

---

### Task 4: `topology/common.py`

**Files:**
- Create: `src/geomcp_python/topology/__init__.py`
- Create: `src/geomcp_python/topology/common.py`
- Test: `tests/test_topology_common.py`

- [ ] **Step 1: Create `src/geomcp_python/topology/__init__.py`** (empty file)

- [ ] **Step 2: Write the failing tests**

Create `tests/test_topology_common.py`:

```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/test_topology_common.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.topology'`

- [ ] **Step 4: Implement `src/geomcp_python/topology/common.py`**

```python
from __future__ import annotations

from dataclasses import dataclass

from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry
from shapely.strtree import STRtree


@dataclass
class PointEntry:
    point: BaseGeometry
    feature: dict


def parse_point_entries(features: list) -> list:
    entries = []
    for feature in features:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            continue
        geometry = feature.get("geometry")
        if not isinstance(geometry, dict) or geometry.get("type") != "Point":
            continue
        entries.append(PointEntry(point=shape(geometry), feature=feature))
    return entries


def parse_line_parts(features: list) -> list:
    parts: list = []
    for feature in features:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            continue
        geometry = feature.get("geometry")
        if not isinstance(geometry, dict):
            continue
        geom_type = geometry.get("type")
        if geom_type == "LineString":
            parts.append(shape(geometry))
        elif geom_type == "MultiLineString":
            parts.extend(shape(geometry).geoms)
    return parts


def parse_polygon_parts(features: list) -> list:
    parts: list = []
    for feature in features:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            continue
        geometry = feature.get("geometry")
        if not isinstance(geometry, dict):
            continue
        geom_type = geometry.get("type")
        if geom_type == "Polygon":
            parts.append(shape(geometry))
        elif geom_type == "MultiPolygon":
            parts.extend(shape(geometry).geoms)
    return parts


def build_strtree(geometries: list) -> STRtree:
    return STRtree(geometries)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/test_topology_common.py -v`
Expected: 9 passed

- [ ] **Step 6: Commit**

```bash
git add src/geomcp_python/topology/__init__.py src/geomcp_python/topology/common.py tests/test_topology_common.py
git commit -m "feat: add topology.common feature parsing and STRtree helper"
```

---

### Task 5: `topology/point/schemas.py`

**Files:**
- Create: `src/geomcp_python/topology/point/__init__.py`
- Create: `src/geomcp_python/topology/point/schemas.py`
- Test: `tests/test_topology_point_schemas.py`

- [ ] **Step 1: Create `src/geomcp_python/topology/point/__init__.py`** (empty file)

- [ ] **Step 2: Write the failing tests**

Create `tests/test_topology_point_schemas.py`:

```python
import jsonschema
import pytest

from geomcp_python.topology.point.schemas import (
    MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA,
    MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA,
    MUST_BE_COVERED_BY_LINE_SCHEMA,
    MUST_BE_DISJOINT_SCHEMA,
    MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA,
    MUST_COINCIDE_WITH_SCHEMA,
)

_ALL_SCHEMAS = [
    MUST_BE_DISJOINT_SCHEMA,
    MUST_COINCIDE_WITH_SCHEMA,
    MUST_BE_COVERED_BY_LINE_SCHEMA,
    MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA,
    MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA,
    MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA,
]

_SOURCE_AND_TARGET_SCHEMAS = [
    MUST_COINCIDE_WITH_SCHEMA,
    MUST_BE_COVERED_BY_LINE_SCHEMA,
    MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA,
    MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA,
    MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA,
]

_POINT_FEATURE = {
    "type": "Feature",
    "geometry": {"type": "Point", "coordinates": [106.7, 10.8]},
    "properties": {"id": "P1"},
}


def test_all_schemas_are_valid_json_schema():
    for schema in _ALL_SCHEMAS:
        jsonschema.Draft7Validator.check_schema(schema)


def test_must_be_disjoint_requires_only_source_features():
    jsonschema.validate({"sourceFeatures": [_POINT_FEATURE]}, MUST_BE_DISJOINT_SCHEMA)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({}, MUST_BE_DISJOINT_SCHEMA)


@pytest.mark.parametrize("schema", _SOURCE_AND_TARGET_SCHEMAS)
def test_source_and_target_schemas_require_both_collections(schema):
    jsonschema.validate({"sourceFeatures": [_POINT_FEATURE], "targetFeatures": [_POINT_FEATURE]}, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"sourceFeatures": [_POINT_FEATURE]}, schema)


def test_tolerance_must_be_non_negative():
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            {"sourceFeatures": [_POINT_FEATURE], "tolerance": -1.0}, MUST_BE_DISJOINT_SCHEMA
        )
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/test_topology_point_schemas.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.topology.point'`

- [ ] **Step 4: Implement `src/geomcp_python/topology/point/schemas.py`**

```python
from __future__ import annotations

FEATURE_SCHEMA = {
    "type": "object",
    "required": ["type", "geometry", "properties"],
    "properties": {
        "type": {"const": "Feature"},
        "geometry": {"type": "object", "description": "Valid GeoJSON geometry"},
        "properties": {
            "type": "object",
            "properties": {"id": {"type": ["string", "number"]}},
        },
    },
}


def _source_only_schema(tolerance_description: str) -> dict:
    return {
        "type": "object",
        "required": ["sourceFeatures"],
        "properties": {
            "sourceFeatures": {
                "type": "array",
                "description": "Primary GeoJSON Feature collection — Point features to check",
                "items": {"$ref": "#/definitions/feature"},
            },
            "tolerance": {
                "type": "number",
                "minimum": 0,
                "default": 0.0,
                "description": tolerance_description,
            },
        },
        "definitions": {"feature": FEATURE_SCHEMA},
    }


def _source_and_target_schema(target_description: str, tolerance_description: str) -> dict:
    return {
        "type": "object",
        "required": ["sourceFeatures", "targetFeatures"],
        "properties": {
            "sourceFeatures": {
                "type": "array",
                "description": "Primary GeoJSON Feature collection — Point features to check",
                "items": {"$ref": "#/definitions/feature"},
            },
            "targetFeatures": {
                "type": "array",
                "description": target_description,
                "items": {"$ref": "#/definitions/feature"},
            },
            "tolerance": {
                "type": "number",
                "minimum": 0,
                "default": 0.0,
                "description": tolerance_description,
            },
        },
        "definitions": {"feature": FEATURE_SCHEMA},
    }


MUST_BE_DISJOINT_SCHEMA = _source_only_schema(
    "Spatial tolerance in meters used for coincidence detection. Default: 0.001"
)
MUST_COINCIDE_WITH_SCHEMA = _source_and_target_schema(
    "Reference GeoJSON Feature collection — Point features to coincide with",
    "Spatial tolerance in meters used for coincidence detection. Default: 0.001",
)
MUST_BE_COVERED_BY_LINE_SCHEMA = _source_and_target_schema(
    "Reference GeoJSON Feature collection — LineString or MultiLineString features",
    "Spatial tolerance in meters for line proximity. Default: 0.001",
)
MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA = _source_and_target_schema(
    "Reference GeoJSON Feature collection — LineString or MultiLineString features",
    "Spatial tolerance in meters for endpoint proximity. Default: 0.001",
)
MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA = _source_and_target_schema(
    "Reference GeoJSON Feature collection — Polygon or MultiPolygon features",
    "Spatial tolerance in meters for boundary proximity. Default: 0.001",
)
MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA = _source_and_target_schema(
    "Reference GeoJSON Feature collection — Polygon or MultiPolygon features",
    "Spatial tolerance in meters used to detect boundary proximity. Default: 0.001",
)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/test_topology_point_schemas.py -v`
Expected: 8 passed (1 + 1 + 5 parametrized + 1)

- [ ] **Step 6: Commit**

```bash
git add src/geomcp_python/topology/point/__init__.py src/geomcp_python/topology/point/schemas.py tests/test_topology_point_schemas.py
git commit -m "feat: add TopologyPoint input schemas"
```

---

### Task 6: `topology/point/rules.py` — MustBeDisjoint, MustCoincideWith

**Files:**
- Create: `src/geomcp_python/topology/point/rules.py`
- Test: `tests/test_topology_point_rules.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_topology_point_rules.py`:

```python
from geomcp_python.topology.point.rules import point_must_be_disjoint, point_must_coincide_with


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_topology_point_rules.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.topology.point.rules'`

- [ ] **Step 3: Implement `src/geomcp_python/topology/point/rules.py`**

```python
from __future__ import annotations

from geomcp_python.common.geo_math import METER_TO_DEG, point_distance_meters, read_tolerance
from geomcp_python.common.geojson_utils import get_feature_id
from geomcp_python.common.topology_result import build_topology_result, make_error_entry
from geomcp_python.registry import ToolResult
from geomcp_python.topology.common import build_strtree, parse_point_entries

RULE_MUST_BE_DISJOINT = "topologyPointMustBeDisjoint"
RULE_MUST_COINCIDE_WITH = "topologyPointMustCoincideWith"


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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_topology_point_rules.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/geomcp_python/topology/point/rules.py tests/test_topology_point_rules.py
git commit -m "feat: add MustBeDisjoint and MustCoincideWith point rules"
```

---

### Task 7: `topology/point/rules.py` — MustBeCoveredByLine, MustBeCoveredByEndpointOf

**Files:**
- Modify: `src/geomcp_python/topology/point/rules.py` (replace entire file content — see Step 1)
- Modify: `tests/test_topology_point_rules.py` (append tests — see Step 2)

- [ ] **Step 1: Replace the entire content of `src/geomcp_python/topology/point/rules.py` with:**

```python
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
```

- [ ] **Step 2: Append these tests to the end of `tests/test_topology_point_rules.py`:**

```python
from geomcp_python.topology.point.rules import point_must_be_covered_by_endpoint_of, point_must_be_covered_by_line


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
```

- [ ] **Step 3: Run tests to verify they fail first, then pass**

Run: `uv run pytest tests/test_topology_point_rules.py -v`
Expected (before Step 1's replacement takes effect — skip if you apply Step 1 before running tests, since a fresh implementation naturally starts failing then passing): after applying both Step 1 and Step 2, running `uv run pytest tests/test_topology_point_rules.py -v` should show 9 passed (5 from Task 6 + 4 new).

- [ ] **Step 4: Commit**

```bash
git add src/geomcp_python/topology/point/rules.py tests/test_topology_point_rules.py
git commit -m "feat: add MustBeCoveredByLine and MustBeCoveredByEndpointOf point rules"
```

---

### Task 8: `topology/point/rules.py` — MustBeCoveredByBoundaryOfPolygon, MustBeProperlyInsidePolygon, registration

**Files:**
- Modify: `src/geomcp_python/topology/point/rules.py` (replace entire file content — see Step 1)
- Modify: `tests/test_topology_point_rules.py` (append tests — see Step 2)

- [ ] **Step 1: Replace the entire content of `src/geomcp_python/topology/point/rules.py` with:**

```python
from __future__ import annotations

from shapely.geometry import Point

from geomcp_python.common.geo_math import METER_TO_DEG, point_distance_meters, read_tolerance
from geomcp_python.common.geojson_utils import get_feature_id
from geomcp_python.common.topology_result import TOPOLOGY_OUTPUT_SCHEMA, build_topology_result, make_error_entry
from geomcp_python.registry import ToolRegistry, ToolResult
from geomcp_python.topology.common import build_strtree, parse_line_parts, parse_point_entries, parse_polygon_parts
from geomcp_python.topology.point import schemas

RULE_MUST_BE_DISJOINT = "topologyPointMustBeDisjoint"
RULE_MUST_COINCIDE_WITH = "topologyPointMustCoincideWith"
RULE_MUST_BE_COVERED_BY_LINE = "topologyPointMustBeCoveredByLine"
RULE_MUST_BE_COVERED_BY_ENDPOINT_OF = "topologyPointMustBeCoveredByEndpointOf"
RULE_MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON = "topologyPointMustBeCoveredByBoundaryOfPolygon"
RULE_MUST_BE_PROPERLY_INSIDE_POLYGON = "topologyPointMustBeProperlyInsidePolygon"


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


def point_must_be_covered_by_boundary_of_polygon(arguments: dict) -> ToolResult:
    tolerance_m = read_tolerance(arguments)
    tolerance_deg = tolerance_m * METER_TO_DEG
    points = parse_point_entries(arguments["sourceFeatures"])
    polygons = parse_polygon_parts(arguments["targetFeatures"])
    boundary_tree = build_strtree([polygon.boundary for polygon in polygons])

    errors = []
    for entry in points:
        on_boundary = len(boundary_tree.query(entry.point, predicate="dwithin", distance=tolerance_deg)) > 0
        if not on_boundary:
            errors.append(make_error_entry(
                RULE_MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON, get_feature_id(entry.feature), None,
                "Must Be Covered By Boundary Of Polygon: point is not on any polygon boundary",
                entry.feature["geometry"],
            ))

    count = len(errors)
    text = (
        f"Topology check passed. All {len(points)} points are on polygon boundaries." if count == 0
        else f"Topology check failed. {count} of {len(points)} points violate Must Be Covered By Boundary Of Polygon."
    )
    return ToolResult(text=text, data=build_topology_result(errors))


def point_must_be_properly_inside_polygon(arguments: dict) -> ToolResult:
    tolerance_m = read_tolerance(arguments)
    tolerance_deg = tolerance_m * METER_TO_DEG
    points = parse_point_entries(arguments["sourceFeatures"])
    polygons = parse_polygon_parts(arguments["targetFeatures"])
    polygon_tree = build_strtree(polygons)

    errors = []
    for entry in points:
        candidates = polygon_tree.query(entry.point, predicate="within")
        properly_inside = any(
            polygons[int(k)].boundary.distance(entry.point) > tolerance_deg for k in candidates
        )
        if not properly_inside:
            errors.append(make_error_entry(
                RULE_MUST_BE_PROPERLY_INSIDE_POLYGON, get_feature_id(entry.feature), None,
                "Must Be Properly Inside Polygon: point is outside or on the boundary of all polygons",
                entry.feature["geometry"],
            ))

    count = len(errors)
    text = (
        f"Topology check passed. All {len(points)} points are properly inside polygons." if count == 0
        else f"Topology check failed. {count} of {len(points)} points violate Must Be Properly Inside Polygon."
    )
    return ToolResult(text=text, data=build_topology_result(errors))


def register_point_rules(registry: ToolRegistry) -> None:
    registry.register(
        name=RULE_MUST_BE_DISJOINT,
        description=(
            "Check that no two points in the same feature class occupy the same location "
            "(ArcGIS topology rule: Must Be Disjoint). Returns error entries for each point "
            "that overlaps another point within the given tolerance."
        ),
        input_schema=schemas.MUST_BE_DISJOINT_SCHEMA,
        handler=point_must_be_disjoint,
        output_schema=TOPOLOGY_OUTPUT_SCHEMA,
    )
    registry.register(
        name=RULE_MUST_COINCIDE_WITH,
        description=(
            "Check that each point in one feature class is coincident with a point in another "
            "feature class (ArcGIS topology rule: Must Coincide With). Returns error entries for "
            "source points not covered by any reference point within the given tolerance."
        ),
        input_schema=schemas.MUST_COINCIDE_WITH_SCHEMA,
        handler=point_must_coincide_with,
        output_schema=TOPOLOGY_OUTPUT_SCHEMA,
    )
    registry.register(
        name=RULE_MUST_BE_COVERED_BY_LINE,
        description=(
            "Check that each point in a feature class lies on a line in another feature class "
            "(ArcGIS topology rule: Point Must Be Covered By Line). Returns error entries for "
            "points not covered by any line within the given tolerance."
        ),
        input_schema=schemas.MUST_BE_COVERED_BY_LINE_SCHEMA,
        handler=point_must_be_covered_by_line,
        output_schema=TOPOLOGY_OUTPUT_SCHEMA,
    )
    registry.register(
        name=RULE_MUST_BE_COVERED_BY_ENDPOINT_OF,
        description=(
            "Check that each point in one feature class is coincident with an endpoint of a line "
            "in another feature class (ArcGIS topology rule: Must Be Covered By Endpoint Of). "
            "Returns error entries for points not covered by any line endpoint within the given tolerance."
        ),
        input_schema=schemas.MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA,
        handler=point_must_be_covered_by_endpoint_of,
        output_schema=TOPOLOGY_OUTPUT_SCHEMA,
    )
    registry.register(
        name=RULE_MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON,
        description=(
            "Check that each point in a feature class lies on the boundary of a polygon in another "
            "feature class (ArcGIS topology rule: Must Be Covered By Boundary Of). Returns error "
            "entries for points not on any polygon boundary within the given tolerance."
        ),
        input_schema=schemas.MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA,
        handler=point_must_be_covered_by_boundary_of_polygon,
        output_schema=TOPOLOGY_OUTPUT_SCHEMA,
    )
    registry.register(
        name=RULE_MUST_BE_PROPERLY_INSIDE_POLYGON,
        description=(
            "Check that each point in a feature class is strictly inside (not on the boundary of) "
            "a polygon in another feature class (ArcGIS topology rule: Must Be Properly Inside). "
            "Returns error entries for points that are outside or touch the boundary of all polygons."
        ),
        input_schema=schemas.MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA,
        handler=point_must_be_properly_inside_polygon,
        output_schema=TOPOLOGY_OUTPUT_SCHEMA,
    )
```

- [ ] **Step 2: Append these tests to the end of `tests/test_topology_point_rules.py`:**

```python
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
```

- [ ] **Step 3: Run tests to verify they pass**

Run: `uv run pytest tests/test_topology_point_rules.py -v`
Expected: 13 passed (9 from Tasks 6-7 + 4 new)

- [ ] **Step 4: Commit**

```bash
git add src/geomcp_python/topology/point/rules.py tests/test_topology_point_rules.py
git commit -m "feat: add MustBeCoveredByBoundaryOfPolygon, MustBeProperlyInsidePolygon, and point rule registration"
```

---

### Task 9: Wire into server + stdio integration tests

**Files:**
- Modify: `src/geomcp_python/server.py`
- Create: `tests/test_topology_point.py`

- [ ] **Step 1: Modify `src/geomcp_python/server.py`**

Change:
```python
from geomcp_python.registry import ToolRegistry
from geomcp_python.spatial_index.geohash_tools import register_geohash_tools


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_geohash_tools(registry)
    return registry
```

To:
```python
from geomcp_python.registry import ToolRegistry
from geomcp_python.spatial_index.geohash_tools import register_geohash_tools
from geomcp_python.topology.point.rules import register_point_rules


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_geohash_tools(registry)
    register_point_rules(registry)
    return registry
```

The rest of `server.py` (`build_server`, `_main`, `run`) is unchanged.

- [ ] **Step 2: Write the integration tests**

Create `tests/test_topology_point.py`:

```python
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
```

- [ ] **Step 3: Run all tests to verify they pass**

Run: `uv run pytest tests/ -v`
Expected: all tests pass (17 from Plan 1 + 7 geo_math + 5 geojson_utils + 5 topology_result + 9 topology_common + 8 topology_point_schemas + 13 topology_point_rules + 5 topology_point integration = 69 total; exact count may drift by a couple if the environment adds/removes a warning-driven test — the important thing is **zero failures**)

- [ ] **Step 4: Commit**

```bash
git add src/geomcp_python/server.py tests/test_topology_point.py
git commit -m "feat: wire TopologyPoint rules into the MCP server and add stdio integration tests"
```

---

### Task 10: README update and final verification

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update the "Status" section of `README.md`**

Change:
```markdown
## Status

- [x] Plan 1: Foundation + Geohash (`geohashEncode`, `geohashDecode`, `geohashNeighbors`)
- [ ] Plan 2: TopologyPoint (9 rules)
- [ ] Plan 3: TopologyLine (16 rules)
- [ ] Plan 4: TopologyPolygon (10 rules)
- [ ] Plan 5: SpatialIndex H3
- [ ] Plan 6: SpatialIndex S2
- [ ] Plan 7: SpatialIndex GeoGrid
```

To:
```markdown
## Status

- [x] Plan 1: Foundation + Geohash (`geohashEncode`, `geohashDecode`, `geohashNeighbors`)
- [x] Plan 2: TopologyPoint (6 rules — see plan doc for a scope correction vs. the original design's "9 rules")
- [ ] Plan 3: TopologyLine (16 rules)
- [ ] Plan 4: TopologyPolygon (10 rules)
- [ ] Plan 5: SpatialIndex H3
- [ ] Plan 6: SpatialIndex S2
- [ ] Plan 7: SpatialIndex GeoGrid
```

- [ ] **Step 2: Run the full test suite one final time**

Run: `uv run pytest tests/ -v`
Expected: all tests pass, zero failures, zero errors.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: mark Plan 2 (TopologyPoint) complete"
```

---

## Self-Review Notes

- **Spec coverage:** All 6 rules that actually exist in the C++ `RegisterPointRules` are ported (Tasks 6-8), each with its own schema (Task 5), sharing the same `common/` + `topology/common.py` infrastructure (Tasks 1-4), wired into the server (Task 9). The "+Grid" variants named in the original design doc are confirmed not to exist in the C++ source and are explicitly called out as out of scope at the top of this plan, not silently dropped.
- **Verified, not guessed:** Every numeric test fixture (distance values, pass/fail point/line/polygon geometries, including a polygon-with-hole case) was executed against the real implementation in a throwaway project before being written into this plan — same discipline as Plan 1's geohash reference values.
- **Type/API consistency:** `ToolResult(text, data)`, `ToolRegistry.register(name, description, input_schema, handler, output_schema=None)` match Plan 1 exactly. `PointEntry(point, feature)`, `parse_point_entries`/`parse_line_parts`/`parse_polygon_parts`/`build_strtree` signatures are used identically across Tasks 4, 6, 7, 8. `make_error_entry(rule, source_id, target_id, message, geometry)` and `build_topology_result(errors)` match the C++ `MakeErrorEntry`/`BuildTopologyResult` field order and naming exactly.
