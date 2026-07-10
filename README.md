# geomcp_python

Python MCP server: topology validation + spatial indexing, ported from the C++
`geomcp` project (`D:\2026\geomcp`). See `docs/superpowers/specs/2026-07-09-topology-spatialindex-design.md`
for the full design and `docs/superpowers/plans/` for the implementation plans.

## Setup

```bash
uv sync
```

## Run the server (stdio)

```bash
uv run geomcp-python
```

## Run tests

```bash
uv run pytest tests/ -v
```

## Status

- [x] Plan 1: Foundation + Geohash (`geohashEncode`, `geohashDecode`, `geohashNeighbors`)
- [x] Plan 2: TopologyPoint (6 rules — see plan doc for a scope correction vs. the original design's "9 rules")
- [ ] Plan 3: TopologyLine (16 rules)
- [ ] Plan 4: TopologyPolygon (10 rules)
- [ ] Plan 5: SpatialIndex H3
- [ ] Plan 6: SpatialIndex S2
- [ ] Plan 7: SpatialIndex GeoGrid
