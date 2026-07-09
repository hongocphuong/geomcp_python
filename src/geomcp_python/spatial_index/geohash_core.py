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
