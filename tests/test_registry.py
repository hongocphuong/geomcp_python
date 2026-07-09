import pytest

from geomcp_python.registry import ToolRegistry, ToolResult


def test_register_and_execute():
    registry = ToolRegistry()

    def handler(arguments: dict) -> ToolResult:
        return ToolResult(text=f"got {arguments['x']}", data={"x": arguments["x"]})

    registry.register(
        name="echo",
        description="Echo x",
        input_schema={"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"]},
        handler=handler,
    )

    result = registry.execute("echo", {"x": 5})

    assert result.text == "got 5"
    assert result.data == {"x": 5}


def test_register_duplicate_name_raises():
    registry = ToolRegistry()
    registry.register("echo", "desc", {}, lambda a: ToolResult("", {}))

    with pytest.raises(ValueError, match="already registered"):
        registry.register("echo", "desc2", {}, lambda a: ToolResult("", {}))


def test_execute_unknown_tool_raises():
    registry = ToolRegistry()

    with pytest.raises(ValueError, match="Unknown tool"):
        registry.execute("nope", {})


def test_list_tools_returns_definitions():
    registry = ToolRegistry()
    registry.register("echo", "desc", {"type": "object"}, lambda a: ToolResult("", {}))

    tools = registry.list_tools()

    assert len(tools) == 1
    assert tools[0].name == "echo"
    assert tools[0].description == "desc"
    assert tools[0].output_schema is None
