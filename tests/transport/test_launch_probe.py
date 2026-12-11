import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

PROBE = Path(__file__).resolve().parents[2] / "scripts" / "stdio_probe.py"


def test_sdk_launch_probe_over_stdio(tmp_path: Path) -> None:
    async def exercise() -> None:
        params = StdioServerParameters(command=sys.executable, args=[str(PROBE)], cwd=tmp_path)
        with (tmp_path / "stderr").open("w+", encoding="utf-8") as diagnostics:
            async with (
                asyncio.timeout(10),
                stdio_client(params, errlog=diagnostics) as (receive, send),
                ClientSession(receive, send) as session,
            ):
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert [tool.name for tool in tools] == ["launch_probe"]
                result = await session.call_tool("launch_probe", {})
                assert not result.is_error
                assert result.structured_content == {"probe": "limitaris-stdio-ok"}
            diagnostics.seek(0)
            assert diagnostics.read() == ""

    asyncio.run(exercise())
