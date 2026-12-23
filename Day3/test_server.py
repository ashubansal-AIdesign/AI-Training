"""Starts the server over stdio and tests it, including attack attempts."""
import asyncio, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    params = StdioServerParameters(command=sys.executable, args=["server.py"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as s:
            await s.initialize()
            print("tools:", [t.name for t in (await s.list_tools()).tools])

            async def check(label, tool, args, expect_error, contains=""):
                r = await s.call_tool(tool, args)
                text = " ".join(c.text for c in r.content)
                ok = bool(r.is_error) == expect_error and contains in text
                print(f"{'PASS' if ok else 'FAIL'}  {label}\n      {text[:100]}")

            await check("list tables", "list_tables", {}, False, "customers")
            await check("describe table", "describe_table", {"table": "orders"}, False, "amount")
            await check("unknown table", "describe_table", {"table": "secrets"}, True, "Unknown table")
            await check("normal select", "run_query",
                        {"sql": "SELECT plan, COUNT(*) n FROM customers GROUP BY plan"}, False, "Enterprise")
            await check("DROP blocked", "run_query", {"sql": "DROP TABLE orders"}, True, "SELECT")
            await check("stacked statement blocked", "run_query",
                        {"sql": "SELECT 1; DELETE FROM orders"}, True, "one statement")
            await check("write hidden in CTE blocked", "run_query",
                        {"sql": "WITH x AS (SELECT 1) DELETE FROM orders"}, True, "blocked")
            await check("row cap", "run_query", {"sql": "SELECT * FROM orders"}, False, '"truncated":false')
            await check("search docs", "search_docs", {"query": "refund"}, False, "refund_policy")
            await check("read doc", "read_doc", {"name": "onboarding"}, False, "kickoff")
            await check("path traversal blocked", "read_doc", {"name": "../server"}, True, "No document")
            print("resources:", [str(t.uri_template) for t in (await s.list_resource_templates()).resource_templates])
            print("prompts:", [p.name for p in (await s.list_prompts()).prompts])

asyncio.run(main())
