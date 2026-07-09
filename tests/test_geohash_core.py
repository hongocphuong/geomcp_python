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
