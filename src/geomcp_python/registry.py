from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class ToolResult:
    text: str
    data: dict


ToolHandler = Callable[[dict], ToolResult]


@dataclass
class ToolDefinition:
    name: str
    description: str
    input_schema: dict
    handler: ToolHandler
    output_schema: Optional[dict] = None


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict,
        handler: ToolHandler,
        output_schema: Optional[dict] = None,
    ) -> None:
        if name in self._tools:
            raise ValueError(f"Tool already registered: {name}")
        self._tools[name] = ToolDefinition(name, description, input_schema, handler, output_schema)

    def execute(self, name: str, arguments: dict) -> ToolResult:
        if name not in self._tools:
            raise ValueError(f"Unknown tool: {name}")
        return self._tools[name].handler(arguments)

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())
