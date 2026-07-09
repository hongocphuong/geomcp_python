import pytest

from geomcp_python.common.geo_math import DEFAULT_TOLERANCE_METERS, METER_TO_DEG, point_distance_meters, read_tolerance


def test_meter_to_deg_matches_equatorial_approximation():
    assert METER_TO_DEG == pytest.approx(1.0 / 111320.0)


def test_point_distance_meters_matches_reference_value():
    # Verified by running pyproj.Geod(ellps="WGS84").inv(...) directly before writing this test.
    distance = point_distance_meters(106.700000, 10.800000, 106.700001, 10.800001)
    assert distance == pytest.approx(0.15554751814308615)


def test_point_distance_meters_zero_for_identical_points():
    assert point_distance_meters(106.7, 10.8, 106.7, 10.8) == pytest.approx(0.0)


def test_read_tolerance_returns_default_when_missing():
    assert read_tolerance({}) == DEFAULT_TOLERANCE_METERS


def test_read_tolerance_returns_explicit_numeric_value():
    assert read_tolerance({"tolerance": 5.0}) == 5.0


def test_read_tolerance_ignores_non_numeric_value():
    assert read_tolerance({"tolerance": "not a number"}) == DEFAULT_TOLERANCE_METERS


def test_read_tolerance_ignores_boolean_value():
    # bool is a subclass of int in Python; a JSON boolean must not be treated as a tolerance.
    assert read_tolerance({"tolerance": True}) == DEFAULT_TOLERANCE_METERS
