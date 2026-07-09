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
