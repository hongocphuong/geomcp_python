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
