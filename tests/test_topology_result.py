import jsonschema

from geomcp_python.common.topology_result import TOPOLOGY_OUTPUT_SCHEMA, build_topology_result, make_error_entry


def test_make_error_entry_shape():
    entry = make_error_entry(
        "topologyPointMustBeDisjoint", "P1", None, "Must Be Disjoint: point overlaps another point",
        {"type": "Point", "coordinates": [106.7, 10.8]},
    )
    assert entry == {
        "rule": "topologyPointMustBeDisjoint",
        "sourceId": "P1",
        "targetId": None,
        "message": "Must Be Disjoint: point overlaps another point",
        "geometry": {"type": "Point", "coordinates": [106.7, 10.8]},
    }


def test_build_topology_result_valid_when_no_errors():
    assert build_topology_result([]) == {"valid": True, "errors": []}


def test_build_topology_result_invalid_when_errors_present():
    errors = [make_error_entry("rule", "P1", None, "msg", {"type": "Point", "coordinates": [0, 0]})]
    result = build_topology_result(errors)
    assert result["valid"] is False
    assert result["errors"] == errors


def test_topology_output_schema_is_valid_json_schema():
    jsonschema.Draft7Validator.check_schema(TOPOLOGY_OUTPUT_SCHEMA)


def test_topology_output_schema_validates_a_real_result():
    result = build_topology_result([
        make_error_entry("rule", "P1", None, "msg", {"type": "Point", "coordinates": [0, 0]})
    ])
    jsonschema.validate(result, TOPOLOGY_OUTPUT_SCHEMA)
