"""Day 2-style Claude agent, but its tools come from the MCP server instead of tools.py."""
import asyncio, os, sys
import anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
MAX_STEPS = 10
SYSTEM = ("You answer questions about company data using the tools. Never invent data. "
          "Explore the schema before querying. If a tool returns an error, read it and fix your call.")


async def run(session, claude, tools, messages):
    for step in range(MAX_STEPS):
        reply = await claude.messages.create(model=MODEL, max_tokens=4096, system=SYSTEM,
                                             tools=tools, messages=messages)
        messages.append({"role": "assistant", "content": reply.content})
        if reply.stop_reason != "tool_use":
            return "".join(b.text for b in reply.content if b.type == "text")
        results = []
        for block in reply.content:
            if block.type == "tool_use":
                res = await session.call_tool(block.name, block.input)
                text = " ".join(c.text for c in res.content if c.type == "text")
                print(f"  [step {step + 1}] {block.name}({block.input}) -> {'ERROR: ' if res.is_error else ''}{text[:100]}")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": text, "is_error": bool(res.is_error)})
        messages.append({"role": "user", "content": results})
    return "Stopped: step limit reached."


async def main():
    params = StdioServerParameters(command=sys.executable, args=["server.py"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = (await session.list_tools()).tools
            # MCP tool definitions map directly onto Claude's tool format
            tools = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
                     for t in listed]
            print("Connected. Tools:", [t["name"] for t in tools])
            claude, history = anthropic.AsyncAnthropic(), []
            while (q := input("\nYou: ").strip()) not in ("", "exit"):
                history.append({"role": "user", "content": q})
                print("Agent:", await run(session, claude, tools, history))

asyncio.run(main())
