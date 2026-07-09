from __future__ import annotations


def get_feature_id(feature: dict):
    properties = feature.get("properties")
    if isinstance(properties, dict) and "id" in properties:
        return properties["id"]
    return None
