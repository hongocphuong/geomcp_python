from geomcp_python.common.geojson_utils import get_feature_id


def test_get_feature_id_returns_id_when_present():
    feature = {"type": "Feature", "geometry": {}, "properties": {"id": "P1"}}
    assert get_feature_id(feature) == "P1"


def test_get_feature_id_returns_numeric_id():
    feature = {"type": "Feature", "geometry": {}, "properties": {"id": 42}}
    assert get_feature_id(feature) == 42


def test_get_feature_id_returns_none_when_properties_missing():
    feature = {"type": "Feature", "geometry": {}}
    assert get_feature_id(feature) is None


def test_get_feature_id_returns_none_when_properties_null():
    feature = {"type": "Feature", "geometry": {}, "properties": None}
    assert get_feature_id(feature) is None


def test_get_feature_id_returns_none_when_id_missing():
    feature = {"type": "Feature", "geometry": {}, "properties": {"name": "no id here"}}
    assert get_feature_id(feature) is None
