"""Official MCP SDK transport, serving only locally over stdio."""

from __future__ import annotations

import asyncio
import logging
import sys
from typing import TYPE_CHECKING

from mcp import MCPError, stdio_server, types
from mcp.server import Server

from limitaris.core.access import Access, PolicyBusyError, PolicyUnavailableError
from limitaris.interfaces.contract import Category, Failure, diagnostic, dispatch, encode

if TYPE_CHECKING:
    from mcp.server import ServerRequestContext
    from mcp.server.context import CallNext, HandlerResult

    from limitaris.core.access import PolicyStore
    from limitaris.interfaces.contract import Endpoint


async def _safe_protocol(ctx: ServerRequestContext[object], call_next: CallNext) -> HandlerResult:
    try:
        return await call_next(ctx)
    except MCPError as error:
        # Keep standard semantics while stripping any raw fields supplied by the SDK.
        if error.error.code in (
            types.INVALID_PARAMS,
            types.INVALID_REQUEST,
            types.METHOD_NOT_FOUND,
        ):
            diagnostic("protocol", Category.INVALID)
            raise MCPError(code=error.error.code, message="Invalid request") from None
        diagnostic("protocol", Category.FAILED)
        raise MCPError(code=types.INTERNAL_ERROR, message="Operation failed") from None
    except ValueError:
        diagnostic("protocol", Category.INVALID)
        raise MCPError(code=types.INVALID_PARAMS, message="Invalid request") from None


async def _serve(access: Access, endpoints: tuple[Endpoint, ...]) -> None:
    index = {entry.operation.value: entry for entry in endpoints}
    if len(index) != len(endpoints):
        raise ValueError  # An invalid registration is a programming error.

    async def list_tools(
        _context: ServerRequestContext[object], _params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        return types.ListToolsResult(
            tools=[
                types.Tool(
                    name=name,
                    description=entry.description,
                    input_schema=entry.input_schema,
                    annotations=types.ToolAnnotations(
                        read_only_hint=True, destructive_hint=False, open_world_hint=False
                    ),
                )
                for name, entry in index.items()
            ]
        )

    async def call_tool(
        _context: ServerRequestContext[object], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        entry = index.get(params.name)
        if entry is None:
            diagnostic("protocol", Category.INVALID)
            result = Failure(Category.INVALID)
        else:
            result = await dispatch(
                entry, access, {} if params.arguments is None else params.arguments
            )
        payload = result.wire()
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=encode(payload))],
            structured_content=payload,
            is_error=isinstance(result, Failure),
        )

    server: Server[object] = Server("limitaris", on_list_tools=list_tools, on_call_tool=call_tool)
    # Disable the SDK's default telemetry middleware; do not accept tracing from env.
    server.middleware[:] = [_safe_protocol]
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def run_stdio(store: PolicyStore, endpoints: tuple[Endpoint, ...]) -> int:
    """Serve a frozen policy until the SDK's tasks and output have shut down."""
    previous = logging.root.manager.disable
    logging.disable(sys.maxsize)  # SDK transport logs may include validation or protocol data.
    try:
        with store.serve() as policy:
            diagnostic("stdio", Category.STARTED)
            try:
                asyncio.run(_serve(Access(policy), endpoints))
            finally:
                diagnostic("stdio", Category.STOPPED)
    except PolicyBusyError:
        diagnostic("stdio", Category.POLICY_BUSY)
        return 1
    except PolicyUnavailableError:
        diagnostic("stdio", Category.POLICY_UNAVAILABLE)
        return 1
    except KeyboardInterrupt:
        return 130
    except Exception:  # noqa: BLE001 - startup/transport failures must be safe too.
        diagnostic("stdio", Category.FAILED)
        return 1
    finally:
        logging.disable(previous)
    return 0
