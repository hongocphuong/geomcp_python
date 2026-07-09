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
