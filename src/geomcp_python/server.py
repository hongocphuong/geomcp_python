from __future__ import annotations

import asyncio

import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from geomcp_python.registry import ToolRegistry
from geomcp_python.spatial_index.geohash_tools import register_geohash_tools
from geomcp_python.topology.point.rules import register_point_rules


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_geohash_tools(registry)
    register_point_rules(registry)
    return registry


def build_server(registry: ToolRegistry) -> Server:
    app = Server("geomcp-python")

    @app.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name=definition.name,
                description=definition.description,
                inputSchema=definition.input_schema,
                outputSchema=definition.output_schema,
            )
            for definition in registry.list_tools()
        ]

    @app.call_tool()
    async def call_tool(name: str, arguments: dict):
        result = registry.execute(name, arguments)
        return [types.TextContent(type="text", text=result.text)], result.data

    return app


async def _main() -> None:
    registry = build_registry()
    app = build_server(registry)
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


def run() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    run()
