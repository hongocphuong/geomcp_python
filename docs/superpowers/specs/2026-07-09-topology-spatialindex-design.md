# geomcp_python — Topology + SpatialIndex port (design)

Date: 2026-07-09
Status: Approved

## Goal

Create a new project at `D:\2026\geomcp_python` that reimplements, in Python, the
subset of `geomcp` (C++, at `D:\2026\geomcp`) that is under active development:
the topology validation rules (`plugins/TopologyPoint`, `plugins/TopologyLine`,
`plugins/TopologyPolygon`) and the grid/index tools (`plugins/SpatialIndex`).

This is the first slice of a larger eventual port. The other 12 plugins
(Boolean, Measurement, Interpolation, Grid, Geos, Transformation, Aggregation,
Classification, Data, FeatureConversion, Random, Helper) are explicitly out of
scope for this spec.

## Why

- `geomcp` (C++) is a 16-DLL MCP server built on boost-geometry/h3/s2geometry/GDAL
  via vcpkg + CMake + MSVC — heavyweight to extend and iterate on.
- The user wants a Python equivalent, starting with the two module families
  that are actively evolving (per the C++ repo's `CLAUDE.md`: "The active area
  of development is `plugins/TopologyPoint/`, `plugins/TopologyLine/`,
  `plugins/TopologyPolygon/`") plus `SpatialIndex` (geohash/H3/S2/GeoGrid tools).
- `plugins/topology_rules/` and `plugins/topology_lines/` in the C++ repo are
  confirmed legacy — not referenced by TopologyPoint/Line/Polygon's
  `RegisterPointRules` / `RegisterLineRules` / `RegisterPolygonRules` — and are
  excluded from the port.

## Scope

### Topology rules to port

**TopologyPoint** (9 rules): MustBeDisjoint(+Grid), MustCoincideWith(+Grid),
MustBeCoveredByLine, MustBeCoveredByEndpointOf, MustBeProperlyInsidePolygon,
MustBeCoveredByBoundaryOfPolygon(+Grid).

**TopologyLine** (16 rules): MustNotSelfIntersect, MustNotSelfOverlap,
MustNotIntersect, MustNotIntersectWith, MustNotIntersectOrTouchInterior,
MustNotIntersectOrTouchInteriorWith, MustNotOverlap, MustNotOverlapWith,
MustNotHaveDangles, MustNotHavePseudoNodes, MustBeSinglePart,
MustBeCoveredByPolygon, MustBeCoveredByBoundaryOf,
MustBeCoveredByFeatureClassOf, EndpointMustBeCoveredBy.

**TopologyPolygon** (10 rules): MustNotOverlap, MustNotOverlapWith,
MustNotHaveGaps, MustBeCoveredBy, MustBeCoveredByFeatureClassOf,
BoundaryMustBeCoveredByBoundaryOf, MustCoverEachOther, ContainsPoint,
ContainsOnePoint, AreaBoundaryMustBeCoveredByBoundaryOf.

### SpatialIndex tools to port (24 tools)

- Geohash: encode, decode, neighbors.
- H3: encode, decode, neighbors, fillPolygon, compact.
- S2: encode, decode, coverPolygon.
- GeoGrid (unified `grid_type: "h3"|"s2"` dispatch, 13 tools): latLngToCell,
  getCellInfo, getNeighbors, polygonCoverage, polylineCoverage,
  rectangleCoverage, compactCells, multilevelCoverage, optimizeCellset,
  findContainingCells, getChildren, getParent, getDirectionalNeighbor.

## Architecture decisions

| Concern | Decision |
|---|---|
| MCP transport/protocol | Official `mcp` Python SDK (stdio JSON-RPC: `initialize`, `tools/list`, `tools/call`). Same request/response shape as `src/server/Server.h` in the C++ repo (`content[].text` + `structuredContent` + `isError`) so existing test patterns still apply conceptually. |
| Geometry engine | `shapely` (GEOS) predicates (`intersects`, `overlaps`, `covers`, `within`, `touches`) instead of hand-rolled tolerance algorithms in `TopologyCommon.cpp`. Accepted trade-off: minor behavioral differences from the C++ tolerance-based implementation (e.g. `IsPointOnRing`, `SegmentsIntersectProper`) are expected and acceptable. |
| Spatial indexing | `shapely.strtree.STRtree` instead of `boost::geometry::index::rtree`. |
| H3 | `h3` (h3-py, official bindings — same underlying C library as the C++ side). |
| S2 | `s2sphere` (pure Python, pip-installable on Windows without a build step). Accepted trade-off: independent reimplementation of `S2RegionCoverer`, covering results may differ from the vcpkg `s2geometry` C++ library, especially after recent covering-algorithm fixes in the C++ repo (commit `94de85629`). |
| Geohash | Hand-written (no dependency; algorithm is small and standard). |
| Meter-based tolerance | `pyproj.Geod` for accurate point-to-point/point-to-line geodesic distance checks; bounding-box expansion for indexing uses the same equatorial degree approximation as the C++ code (`kMeterToDeg = 1/111320`). |
| Packaging | `uv` + `pyproject.toml`. |

## Project layout

```
geomcp_python/
  pyproject.toml
  src/geomcp_python/
    server.py                  # mcp.server wiring, stdio entrypoint
    registry.py                 # ToolRegistry: register/execute/list_tools
    common/
      geojson_utils.py          # wrap-as-FeatureCollection, feature id, ensure properties
      topology_result.py        # MakeErrorEntry / BuildTopologyResult (standard output shape)
      geo_math.py               # haversine, meter<->degree helpers, pyproj.Geod wrapper
    topology/
      common.py                 # shapely-based feature parsing (points/lines/polygons+holes), STRtree helpers
      point/
        rules.py
        schemas.py
      line/
        rules.py
        schemas.py
      polygon/
        rules.py
        schemas.py
    spatial_index/
      geohash_tools.py
      h3_tools.py
      s2_tools.py
      geogrid_tools.py          # dispatches on grid_type "h3" / "s2"
  tests/
    conftest.py                  # spawn server over stdio, send JSON-RPC tools/call
    test_topology_point.py
    test_topology_line.py
    test_topology_polygon.py
    test_spatial_index.py
```

## Tool registry pattern

Each rule/tool is a plain function `(arguments: dict) -> ToolResult` where
`ToolResult = {"text": str, "data": dict}`. `ToolRegistry.register(name,
description, json_schema)` records the tool; `server.py` iterates the registry
and wires each into the `mcp` SDK's tool-call dispatch, producing the same
`content` / `structuredContent` / `isError` response shape the C++ server
produces today.

## Testing strategy

New Python tests modeled on the C++ repo's `test/test-classification-stdio.py`:
spawn the `geomcp_python` server as a subprocess over stdio, send `tools/call`
JSON-RPC requests, assert on `structuredContent`. Tests validate behavior
against hand-picked GeoJSON fixtures (self-intersecting line, polygon with a
gap, overlapping polygons, etc.) — not byte-for-byte parity against the C++
server, since the shapely/s2sphere engine swap is an accepted behavioral
trade-off.

## Out of scope

- The other 12 plugins (Boolean, Measurement, Interpolation, Grid, Geos,
  Transformation, Aggregation, Classification, Data, FeatureConversion,
  Random, Helper).
- `plugins/topology_rules/`, `plugins/topology_lines/`, `HandleTool` (legacy,
  unused by the active topology plugins in the C++ repo).
- SSE / HTTP-stream transports (C++ side supports `--sse` / `--httpstream`;
  Python port starts stdio-only).
- Byte-for-byte output parity with the C++ server.
