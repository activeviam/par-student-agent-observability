"""List ALL tools exposed by the Atoti MCP server (following pagination)."""

import asyncio
import json
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import PaginatedRequestParams


async def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:9090/mcp"
    async with streamable_http_client(url) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            all_tools = []
            cursor = None
            while True:
                page = await session.list_tools(params=PaginatedRequestParams(cursor=cursor) if cursor else None)
                all_tools.extend(page.tools)
                cursor = page.next_cursor
                if not cursor:
                    break
            print(f"MCP server at {url} exposes {len(all_tools)} tools:\n")
            for t in sorted(all_tools, key=lambda t: t.name):
                desc = (t.description or "").strip().splitlines()
                print(f"- {t.name}: {desc[0][:120] if desc else ''}")
            with open("mcp_tools.json", "w", encoding="utf-8") as f:
                json.dump([t.model_dump(mode="json") for t in all_tools], f, indent=2, ensure_ascii=False)
            print("\nFull schemas saved to mcp_tools.json")


if __name__ == "__main__":
    asyncio.run(main())
