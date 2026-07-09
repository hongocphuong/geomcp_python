import jsonschema
import pytest

from geomcp_python.topology.point.schemas import (
    MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA,
    MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA,
    MUST_BE_COVERED_BY_LINE_SCHEMA,
    MUST_BE_DISJOINT_SCHEMA,
    MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA,
    MUST_COINCIDE_WITH_SCHEMA,
)

_ALL_SCHEMAS = [
    MUST_BE_DISJOINT_SCHEMA,
    MUST_COINCIDE_WITH_SCHEMA,
    MUST_BE_COVERED_BY_LINE_SCHEMA,
    MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA,
    MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA,
    MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA,
]

_SOURCE_AND_TARGET_SCHEMAS = [
    MUST_COINCIDE_WITH_SCHEMA,
    MUST_BE_COVERED_BY_LINE_SCHEMA,
    MUST_BE_COVERED_BY_ENDPOINT_OF_SCHEMA,
    MUST_BE_COVERED_BY_BOUNDARY_OF_POLYGON_SCHEMA,
    MUST_BE_PROPERLY_INSIDE_POLYGON_SCHEMA,
]

_POINT_FEATURE = {
    "type": "Feature",
    "geometry": {"type": "Point", "coordinates": [106.7, 10.8]},
    "properties": {"id": "P1"},
}


def test_all_schemas_are_valid_json_schema():
    for schema in _ALL_SCHEMAS:
        jsonschema.Draft7Validator.check_schema(schema)


def test_must_be_disjoint_requires_only_source_features():
    jsonschema.validate({"sourceFeatures": [_POINT_FEATURE]}, MUST_BE_DISJOINT_SCHEMA)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({}, MUST_BE_DISJOINT_SCHEMA)


@pytest.mark.parametrize("schema", _SOURCE_AND_TARGET_SCHEMAS)
def test_source_and_target_schemas_require_both_collections(schema):
    jsonschema.validate({"sourceFeatures": [_POINT_FEATURE], "targetFeatures": [_POINT_FEATURE]}, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"sourceFeatures": [_POINT_FEATURE]}, schema)


def test_tolerance_must_be_non_negative():
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            {"sourceFeatures": [_POINT_FEATURE], "tolerance": -1.0}, MUST_BE_DISJOINT_SCHEMA
        )
