"""The Day 2 ticket agent rebuilt on the Claude Agent SDK. Same tools, plus an approval callback for writes."""
import asyncio
import os

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient, PermissionResultAllow,
                              PermissionResultDeny, ResultMessage, TextBlock, ToolUseBlock,
                              create_sdk_mcp_server, tool)

from tools import SPECS, run_tool

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
SERVER = "tickets"
WRITE_TOOLS = {"update_ticket_status", "add_ticket_comment"}
READ_TOOLS = [s["name"] for s in SPECS if s["name"] not in WRITE_TOOLS]
SYSTEM = ("You are a support assistant with access to a ticketing system and CRM. Never invent data; use the tools. "
          "If a change is REJECTED by the reviewer, do not retry it; tell the user it was not made.")


def make_tool(spec):
    """Wrap one Day 2 tool as an in-process MCP tool. The SDK runs the agent loop; we only supply the tool."""
    @tool(spec["name"], spec["description"], spec["input_schema"])
    async def handler(args):
        text, failed = run_tool(spec["name"], args)
        return {"content": [{"type": "text", "text": text}], "is_error": failed}
    return handler


async def approve(tool_name, input_data, context):
    """Called by the SDK for every tool that is not pre-approved in allowed_tools."""
    short = tool_name.split("__")[-1]
    if short in WRITE_TOOLS:
        answer = await asyncio.to_thread(input, f"\nAPPROVE {short} {input_data}? [y/n] ")
        if answer.strip().lower().startswith("y"):
            return PermissionResultAllow()
        return PermissionResultDeny(message="REJECTED by the human reviewer. Do not retry.")
    return PermissionResultDeny(message=f"{tool_name} is not permitted.")


def build_options():
    return ClaudeAgentOptions(
        system_prompt=SYSTEM,
        model=MODEL,
        tools=[],  # no built-in tools: no file or shell access
        mcp_servers={SERVER: create_sdk_mcp_server(SERVER, tools=[make_tool(s) for s in SPECS])},
        allowed_tools=[f"mcp__{SERVER}__{n}" for n in READ_TOOLS],  # auto-approved. Write tools are left OUT so they reach `approve`.
        can_use_tool=approve,
        max_turns=12,
        max_budget_usd=0.50,
    )


async def main():
    async with ClaudeSDKClient(options=build_options()) as client:
        while (q := (await asyncio.to_thread(input, "\nYou: ")).strip()) not in ("", "exit"):
            await client.query(q)
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, ToolUseBlock):
                            print(f"  [tool] {block.name}({block.input})")
                        elif isinstance(block, TextBlock):
                            print("Agent:", block.text)
                elif isinstance(msg, ResultMessage):
                    print(f"  ({msg.num_turns} turns, cost ${msg.total_cost_usd})")


if __name__ == "__main__":
    asyncio.run(main())
