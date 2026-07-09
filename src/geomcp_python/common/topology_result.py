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
