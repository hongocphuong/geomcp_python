# geomcp_python Plan 1: Foundation + Geohash Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the `geomcp_python` project skeleton — package layout, `ToolRegistry`, the `mcp` SDK stdio server wiring — and prove the whole pipeline end-to-end by porting the simplest SpatialIndex tool family (`geohashEncode` / `geohashDecode` / `geohashNeighbors`) from the C++ `geomcp` project.

**Architecture:** A plain-function `ToolRegistry` (name → `(arguments: dict) -> ToolResult`) is populated by per-subsystem `register_*` functions and wired into the official `mcp` Python SDK's low-level `Server` via `@app.list_tools()` / `@app.call_tool()`, producing the same `content[] / structuredContent / isError` response envelope the C++ server produces today (verified against `D:\2026\geomcp\src\main.cpp:273-307` and `plugins\SpatialIndex\SpatialIndexTools.cpp`). Geohash is a pure, dependency-free algorithm, so it is the cheapest way to validate the registry+server plumbing before the heavier topology/H3/S2 subsystems (later plans) are added.

**Tech Stack:** Python 3.11+, `uv` (packaging/venv), official `mcp` SDK (`mcp` package, low-level `Server` + `stdio_server`), `pytest`.

**Reference (do not modify):** `D:\2026\geomcp` (C++ original) — `src/server/Server.h`, `src/main.cpp:273-307` (response envelope), `plugins/SpatialIndex/SpatialIndexSchemas.cpp` and `SpatialIndexTools.cpp` (geohash schemas/behavior), `plugins/ToolRegistry.h` (registry shape), `test/test-classification-stdio.py` (stdio test pattern).

**Verified before writing this plan:** every code snippet below was built and run end-to-end in a throwaway `uv` project (spawned the server as a subprocess, sent real `initialize` / `tools/list` / `tools/call` JSON-RPC messages over stdio). Confirmed: response shape is `{"content":[{"type":"text","text":...}], "structuredContent": {...}, "isError": bool}`; unknown-tool calls return `isError: true` automatically; `geohashEncode(42.6, -5.6, 5) == "ezs42"` (canonical reference value) round-trips correctly through decode and neighbors.

---

## Scope note

The full design (`docs/superpowers/specs/2026-07-09-topology-spatialindex-design.md`) covers 35 topology rules (Point/Line/Polygon) plus 24 SpatialIndex tools (Geohash/H3/S2/GeoGrid) — too large for one plan. This is **Plan 1 of a series**, covering only the foundation + Geohash (3 tools). Planned follow-ups, each its own plan document (do not implement them here):

- Plan 2: TopologyPoint (9 rules) — introduces `common/geojson_utils.py`, `common/topology_result.py`, `common/geo_math.py`, `topology/common.py`.
- Plan 3: TopologyLine (16 rules)
- Plan 4: TopologyPolygon (10 rules)
- Plan 5: SpatialIndex H3 (raw H3 tools: encode/decode/neighbors/fillPolygon/compact)
- Plan 6: SpatialIndex S2 (raw S2 tools: encode/decode/coverPolygon)
- Plan 7: SpatialIndex GeoGrid (13 unified h3/s2-dispatch tools, depends on Plans 5 and 6)

## File Structure

```
geomcp_python/
  pyproject.toml
  src/geomcp_python/
    __init__.py
    registry.py                        # ToolRegistry / ToolResult / ToolDefinition
    server.py                          # mcp SDK wiring, stdio entrypoint
    spatial_index/
      __init__.py
      geohash_core.py                  # pure encode/decode/neighbors algorithm, no MCP deps
      geohash_tools.py                 # ToolResult wrappers + schemas + register_geohash_tools
  tests/
    conftest.py                        # ServerSession fixture: spawn server over stdio, JSON-RPC helpers
    test_registry.py
    test_geohash_core.py
    test_geohash_tools.py
    test_spatial_index.py              # integration: real subprocess round trip
```

- `geohash_core.py` is split out from `geohash_tools.py` (beyond what the design doc's file list shows) because the geohash bit-twiddling algorithm has zero MCP/schema concerns and is far easier to unit-test in isolation. `geohash_tools.py` remains the module `server.py` imports, matching the design.

---

### Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `src/geomcp_python/__init__.py`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[project]
name = "geomcp-python"
version = "0.1.0"
description = "Python MCP server: topology validation + spatial indexing (geohash/H3/S2)"
requires-python = ">=3.11"
dependencies = [
    "mcp>=1.28.1",
]

[project.scripts]
geomcp-python = "geomcp_python.server:run"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/geomcp_python"]

[tool.pytest.ini_options]
testpaths = ["tests"]

[dependency-groups]
dev = [
    "pytest>=8.0.0",
]
```

- [ ] **Step 2: Create `src/geomcp_python/__init__.py`**

```python
__version__ = "0.1.0"
```

- [ ] **Step 3: Sync the environment**

Run: `uv sync`
Expected: creates `.venv/` and `uv.lock`, installs `mcp` + `pytest`, no errors.

- [ ] **Step 4: Verify the package imports**

Run: `uv run python -c "import geomcp_python; print(geomcp_python.__version__)"`
Expected: `0.1.0`

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml src/geomcp_python/__init__.py uv.lock
git commit -m "chore: scaffold geomcp_python project with uv"
```

---

### Task 2: ToolRegistry

**Files:**
- Create: `src/geomcp_python/registry.py`
- Test: `tests/test_registry.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_registry.py`:

```python
import pytest

from geomcp_python.registry import ToolRegistry, ToolResult


def test_register_and_execute():
    registry = ToolRegistry()

    def handler(arguments: dict) -> ToolResult:
        return ToolResult(text=f"got {arguments['x']}", data={"x": arguments["x"]})

    registry.register(
        name="echo",
        description="Echo x",
        input_schema={"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"]},
        handler=handler,
    )

    result = registry.execute("echo", {"x": 5})

    assert result.text == "got 5"
    assert result.data == {"x": 5}


def test_register_duplicate_name_raises():
    registry = ToolRegistry()
    registry.register("echo", "desc", {}, lambda a: ToolResult("", {}))

    with pytest.raises(ValueError, match="already registered"):
        registry.register("echo", "desc2", {}, lambda a: ToolResult("", {}))


def test_execute_unknown_tool_raises():
    registry = ToolRegistry()

    with pytest.raises(ValueError, match="Unknown tool"):
        registry.execute("nope", {})


def test_list_tools_returns_definitions():
    registry = ToolRegistry()
    registry.register("echo", "desc", {"type": "object"}, lambda a: ToolResult("", {}))

    tools = registry.list_tools()

    assert len(tools) == 1
    assert tools[0].name == "echo"
    assert tools[0].description == "desc"
    assert tools[0].output_schema is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_registry.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.registry'`

- [ ] **Step 3: Implement `src/geomcp_python/registry.py`**

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class ToolResult:
    text: str
    data: dict


ToolHandler = Callable[[dict], ToolResult]


@dataclass
class ToolDefinition:
    name: str
    description: str
    input_schema: dict
    handler: ToolHandler
    output_schema: Optional[dict] = None


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict,
        handler: ToolHandler,
        output_schema: Optional[dict] = None,
    ) -> None:
        if name in self._tools:
            raise ValueError(f"Tool already registered: {name}")
        self._tools[name] = ToolDefinition(name, description, input_schema, handler, output_schema)

    def execute(self, name: str, arguments: dict) -> ToolResult:
        if name not in self._tools:
            raise ValueError(f"Unknown tool: {name}")
        return self._tools[name].handler(arguments)

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_registry.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/geomcp_python/registry.py tests/test_registry.py
git commit -m "feat: add ToolRegistry"
```

---

### Task 3: Geohash core algorithm

**Files:**
- Create: `src/geomcp_python/spatial_index/__init__.py`
- Create: `src/geomcp_python/spatial_index/geohash_core.py`
- Test: `tests/test_geohash_core.py`

- [ ] **Step 1: Create `src/geomcp_python/spatial_index/__init__.py`** (empty file)

- [ ] **Step 2: Write the failing tests**

Create `tests/test_geohash_core.py`:

```python
from geomcp_python.spatial_index.geohash_core import GeohashBox, decode, encode, neighbors


def test_encode_matches_reference_value():
    # Canonical geohash reference value (Wikipedia's Geohash example).
    assert encode(42.6, -5.6, 5) == "ezs42"


def test_decode_matches_reference_bbox():
    box = decode("ezs42")

    assert box == GeohashBox(
        min_lat=42.5830078125,
        max_lat=42.626953125,
        min_lng=-5.625,
        max_lng=-5.5810546875,
    )


def test_encode_decode_round_trip_stays_within_bbox():
    geohash = encode(10.8, 106.7, 7)
    box = decode(geohash)

    assert box.min_lat <= 10.8 <= box.max_lat
    assert box.min_lng <= 106.7 <= box.max_lng


def test_neighbors_returns_eight_compass_directions():
    result = neighbors("ezs42")

    assert result == {
        "n": "ezs48", "ne": "ezs49", "e": "ezs43", "se": "ezs41",
        "s": "ezs40", "sw": "ezefp", "w": "ezefr", "nw": "ezefx",
    }
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/test_geohash_core.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.spatial_index'`

- [ ] **Step 4: Implement `src/geomcp_python/spatial_index/geohash_core.py`**

```python
from __future__ import annotations

from typing import NamedTuple

_BASE32 = "0123456789bcdefghjkmnpqrstuvwxyz"
_BITS = (16, 8, 4, 2, 1)
_DIRECTIONS = {
    "n": (1, 0), "ne": (1, 1), "e": (0, 1), "se": (-1, 1),
    "s": (-1, 0), "sw": (-1, -1), "w": (0, -1), "nw": (1, -1),
}


class GeohashBox(NamedTuple):
    min_lat: float
    max_lat: float
    min_lng: float
    max_lng: float


def encode(lat: float, lng: float, precision: int) -> str:
    lat_range = [-90.0, 90.0]
    lng_range = [-180.0, 180.0]
    chars: list[str] = []
    bit_index = 0
    char_code = 0
    even = True
    while len(chars) < precision:
        if even:
            mid = (lng_range[0] + lng_range[1]) / 2
            if lng > mid:
                char_code |= _BITS[bit_index]
                lng_range[0] = mid
            else:
                lng_range[1] = mid
        else:
            mid = (lat_range[0] + lat_range[1]) / 2
            if lat > mid:
                char_code |= _BITS[bit_index]
                lat_range[0] = mid
            else:
                lat_range[1] = mid
        even = not even
        if bit_index < 4:
            bit_index += 1
        else:
            chars.append(_BASE32[char_code])
            bit_index = 0
            char_code = 0
    return "".join(chars)


def decode(geohash: str) -> GeohashBox:
    lat_range = [-90.0, 90.0]
    lng_range = [-180.0, 180.0]
    even = True
    for char in geohash:
        char_code = _BASE32.index(char)
        for mask in _BITS:
            if even:
                mid = (lng_range[0] + lng_range[1]) / 2
                if char_code & mask:
                    lng_range[0] = mid
                else:
                    lng_range[1] = mid
            else:
                mid = (lat_range[0] + lat_range[1]) / 2
                if char_code & mask:
                    lat_range[0] = mid
                else:
                    lat_range[1] = mid
            even = not even
    return GeohashBox(lat_range[0], lat_range[1], lng_range[0], lng_range[1])


def neighbors(geohash: str) -> dict[str, str]:
    precision = len(geohash)
    box = decode(geohash)
    center_lat = (box.min_lat + box.max_lat) / 2
    center_lng = (box.min_lng + box.max_lng) / 2
    lat_span = box.max_lat - box.min_lat
    lng_span = box.max_lng - box.min_lng
    result: dict[str, str] = {}
    for name, (dlat, dlng) in _DIRECTIONS.items():
        n_lat = max(-90.0, min(90.0, center_lat + dlat * lat_span))
        n_lng = ((center_lng + dlng * lng_span + 180.0) % 360.0) - 180.0
        result[name] = encode(n_lat, n_lng, precision)
    return result
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/test_geohash_core.py -v`
Expected: 4 passed

- [ ] **Step 6: Commit**

```bash
git add src/geomcp_python/spatial_index/__init__.py src/geomcp_python/spatial_index/geohash_core.py tests/test_geohash_core.py
git commit -m "feat: add geohash core encode/decode/neighbors algorithm"
```

---

### Task 4: Geohash MCP tool wrappers

**Files:**
- Create: `src/geomcp_python/spatial_index/geohash_tools.py`
- Test: `tests/test_geohash_tools.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_geohash_tools.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_geohash_tools.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'geomcp_python.spatial_index.geohash_tools'`

- [ ] **Step 3: Implement `src/geomcp_python/spatial_index/geohash_tools.py`**

```python
from __future__ import annotations

from geomcp_python.registry import ToolRegistry, ToolResult
from geomcp_python.spatial_index import geohash_core

GEOHASH_ENCODE_NAME = "geohashEncode"
GEOHASH_DECODE_NAME = "geohashDecode"
GEOHASH_NEIGHBORS_NAME = "geohashNeighbors"

_ENCODE_SCHEMA = {
    "type": "object",
    "properties": {
        "lat": {"type": "number", "minimum": -90, "maximum": 90},
        "lng": {"type": "number", "minimum": -180, "maximum": 180},
        "precision": {"type": "integer", "minimum": 1, "maximum": 12},
    },
    "required": ["lat", "lng", "precision"],
    "additionalProperties": False,
}

_DECODE_SCHEMA = {
    "type": "object",
    "properties": {"geohash": {"type": "string", "minLength": 1}},
    "required": ["geohash"],
    "additionalProperties": False,
}

_NEIGHBORS_SCHEMA = {
    "type": "object",
    "properties": {"geohash": {"type": "string", "minLength": 1}},
    "required": ["geohash"],
    "additionalProperties": False,
}


def geohash_encode(arguments: dict) -> ToolResult:
    lat = float(arguments["lat"])
    lng = float(arguments["lng"])
    precision = int(arguments["precision"])
    geohash = geohash_core.encode(lat, lng, precision)
    return ToolResult(
        text=f"Geohash: {geohash}",
        data={"geohash": geohash, "lat": lat, "lng": lng, "precision": precision},
    )


def geohash_decode(arguments: dict) -> ToolResult:
    geohash = arguments["geohash"]
    box = geohash_core.decode(geohash)
    lat = (box.min_lat + box.max_lat) / 2
    lng = (box.min_lng + box.max_lng) / 2
    lat_error = (box.max_lat - box.min_lat) / 2
    lng_error = (box.max_lng - box.min_lng) / 2
    return ToolResult(
        text=f"Decoded '{geohash}': lat={lat:.6f}, lng={lng:.6f}",
        data={
            "geohash": geohash,
            "lat": lat,
            "lng": lng,
            "bbox": [box.min_lng, box.min_lat, box.max_lng, box.max_lat],
            "lat_error": lat_error,
            "lng_error": lng_error,
        },
    )


def geohash_neighbors(arguments: dict) -> ToolResult:
    geohash = arguments["geohash"]
    neighbor_cells = geohash_core.neighbors(geohash)
    return ToolResult(
        text=f"Neighbors of '{geohash}': 8 cells.",
        data={"geohash": geohash, "neighbors": neighbor_cells},
    )


def register_geohash_tools(registry: ToolRegistry) -> None:
    registry.register(
        name=GEOHASH_ENCODE_NAME,
        description="Encode a latitude/longitude pair into a geohash string at the given precision.",
        input_schema=_ENCODE_SCHEMA,
        handler=geohash_encode,
    )
    registry.register(
        name=GEOHASH_DECODE_NAME,
        description="Decode a geohash string into its center point and bounding box.",
        input_schema=_DECODE_SCHEMA,
        handler=geohash_decode,
    )
    registry.register(
        name=GEOHASH_NEIGHBORS_NAME,
        description="Compute the 8 compass-direction neighbor geohashes of a geohash cell.",
        input_schema=_NEIGHBORS_SCHEMA,
        handler=geohash_neighbors,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_geohash_tools.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/geomcp_python/spatial_index/geohash_tools.py tests/test_geohash_tools.py
git commit -m "feat: add geohash MCP tool wrappers"
```

---

### Task 5: Server wiring + stdio integration tests

**Files:**
- Create: `src/geomcp_python/server.py`
- Create: `tests/conftest.py`
- Create: `tests/test_spatial_index.py`

- [ ] **Step 1: Implement `src/geomcp_python/server.py`**

(This is thin wiring glue around the `mcp` SDK and the registry already covered by unit tests in Tasks 2 and 4; it is verified by the integration test in Step 3 below rather than a standalone unit test.)

```python
from __future__ import annotations

import asyncio

import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from geomcp_python.registry import ToolRegistry
from geomcp_python.spatial_index.geohash_tools import register_geohash_tools


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_geohash_tools(registry)
    return registry


def build_server(registry: ToolRegistry) -> Server:
    app = Server("geomcp-python")

    @app.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name=definition.name,
                description=definition.description,
                inputSchema=definition.input_schema,
                outputSchema=definition.output_schema,
            )
            for definition in registry.list_tools()
        ]

    @app.call_tool()
    async def call_tool(name: str, arguments: dict):
        result = registry.execute(name, arguments)
        return [types.TextContent(type="text", text=result.text)], result.data

    return app


async def _main() -> None:
    registry = build_registry()
    app = build_server(registry)
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


def run() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    run()
```

- [ ] **Step 2: Create `tests/conftest.py`**

```python
from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field

import pytest


@dataclass
class ServerSession:
    process: subprocess.Popen
    next_id: int = field(default=1)

    def request(self, method: str, params: dict) -> dict:
        payload = {"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params}
        self.next_id += 1
        assert self.process.stdin is not None
        assert self.process.stdout is not None
        self.process.stdin.write(json.dumps(payload) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        assert line, "server closed stdout without responding"
        return json.loads(line)

    def notify(self, method: str, params: dict) -> None:
        payload = {"jsonrpc": "2.0", "method": method, "params": params}
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(payload) + "\n")
        self.process.stdin.flush()

    def initialize(self) -> dict:
        response = self.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "geomcp-python-tests", "version": "1.0.0"},
            },
        )
        self.notify("notifications/initialized", {})
        return response

    def list_tools(self) -> dict:
        return self.request("tools/list", {})

    def call_tool(self, name: str, arguments: dict) -> dict:
        return self.request("tools/call", {"name": name, "arguments": arguments})


@pytest.fixture
def server_session():
    process = subprocess.Popen(
        [sys.executable, "-m", "geomcp_python.server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        bufsize=1,
    )
    session = ServerSession(process=process)
    session.initialize()
    try:
        yield session
    finally:
        if process.stdin:
            process.stdin.close()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
```

- [ ] **Step 3: Write the integration tests**

Create `tests/test_spatial_index.py`:

```python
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
```

- [ ] **Step 4: Run all tests to verify they pass**

Run: `uv run pytest tests/ -v`
Expected: all tests pass (17 total: 4 registry + 4 geohash_core + 4 geohash_tools + 5 spatial_index integration)

- [ ] **Step 5: Commit**

```bash
git add src/geomcp_python/server.py tests/conftest.py tests/test_spatial_index.py
git commit -m "feat: wire mcp stdio server and add end-to-end geohash tests"
```

---

### Task 6: README and final verification

**Files:**
- Create: `README.md`

- [ ] **Step 1: Create `README.md`**

```markdown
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
- [ ] Plan 2: TopologyPoint (9 rules)
- [ ] Plan 3: TopologyLine (16 rules)
- [ ] Plan 4: TopologyPolygon (10 rules)
- [ ] Plan 5: SpatialIndex H3
- [ ] Plan 6: SpatialIndex S2
- [ ] Plan 7: SpatialIndex GeoGrid
```

- [ ] **Step 2: Run the full test suite one final time**

Run: `uv run pytest tests/ -v`
Expected: all tests pass, no warnings about missing fixtures or import errors.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: add README with setup and plan status"
```

---

## Self-Review Notes

- **Spec coverage:** Task 1–6 cover the "Packaging" (`uv` + `pyproject.toml`), "Tool registry pattern", "MCP transport/protocol", and the Geohash portion of "SpatialIndex tools to port" rows of the design's architecture table. Topology, H3, S2, and GeoGrid are explicitly deferred to Plans 2–7 (see Scope note above) — not gaps, by design.
- **Response shape parity:** verified live against the C++ reference (`content[].text` + `structuredContent` + `isError`), not just inferred from the design doc.
- **Type consistency:** `ToolResult(text, data)` and `ToolRegistry.register(name, description, input_schema, handler, output_schema=None)` / `.execute(name, arguments)` / `.list_tools()` are used identically across Tasks 2, 4, and 5 — no signature drift.
