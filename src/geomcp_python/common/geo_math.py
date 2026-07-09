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
