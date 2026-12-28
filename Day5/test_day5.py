"""Offline tests (no API key, no network): LangGraph approval flow and Claude Agent SDK wiring."""
import asyncio
from types import SimpleNamespace as NS
from langchain_core.messages import AIMessage
from langgraph.types import Command

import langgraph_agent as lg
import claude_sdk_agent as sdk

def report(ok, label, extra=""):
    print(f"{'PASS' if ok else 'FAIL'}  {label}  {extra}")

# ---------- LangGraph: scripted fake model + stubbed tool runner ----------
calls = []
lg.run_tool = lambda name, args: (calls.append(name) or f"ok:{name}", False)

def call(name, args, cid): return {"name": name, "args": args, "id": cid, "type": "tool_call"}

class FakeLLM:
    def __init__(self, script): self.script = iter(script)
    def invoke(self, messages): return next(self.script)

def run_flow(decisions, n_writes=2):
    calls.clear()
    tool_calls = [call("get_ticket", {"ticket_id": "T-101"}, "c0")]
    if n_writes >= 1: tool_calls.append(call("update_ticket_status", {"ticket_id": "T-101", "status": "resolved"}, "c1"))
    if n_writes >= 2: tool_calls.append(call("add_ticket_comment", {"ticket_id": "T-101", "comment": "fixed"}, "c2"))
    lg._llm = FakeLLM([AIMessage(content="", tool_calls=tool_calls), AIMessage(content="All done.")])
    graph = lg.build_graph()
    cfg = {"configurable": {"thread_id": "t"}}
    result = graph.invoke({"messages": [("user", "go")]}, cfg)
    prompts = []
    for d in decisions:
        assert result.get("__interrupt__"), "expected the graph to pause"
        prompts.append(result["__interrupt__"][0].value["tool"])
        result = graph.invoke(Command(resume=d), cfg)
    return result, prompts

result, prompts = run_flow(["approve", "reject"])
msgs = result["messages"]
report(prompts == ["update_ticket_status", "add_ticket_comment"], "graph pauses once per write call, not for reads", f"({prompts})")
report(calls == ["get_ticket", "update_ticket_status"], "approved + read tools ran exactly once; rejected tool never ran", f"({calls})")
report(any("REJECTED" in str(m.content) for m in msgs), "rejection is reported back to the model")
report(lg.final_text(msgs[-1]) == "All done." and not result.get("__interrupt__"), "graph finishes after the last resume")

result, _ = run_flow([], n_writes=0)
report(calls == ["get_ticket"] and not result.get("__interrupt__"), "read-only requests never pause")

# ---------- Claude Agent SDK: tools, permissions, options ----------
opts = sdk.build_options()
server_tools = opts.mcp_servers[sdk.SERVER]
report(len(sdk.SPECS) == 5 and server_tools["type"] == "sdk", "5 Day 2 tools exposed through an in-process MCP server")
report(all(n.startswith("mcp__tickets__") for n in opts.allowed_tools) and len(opts.allowed_tools) == 3,
       "only the 3 read tools are auto-approved", f"({[t.split('__')[-1] for t in opts.allowed_tools]})")
report(not any(w in t for t in opts.allowed_tools for w in sdk.WRITE_TOOLS), "write tools are NOT in allowed_tools, so they reach the approval callback")

sdk.run_tool = lambda name, args: (f"ran {name}", False)
handler = sdk.make_tool(sdk.SPECS[1])           # get_ticket
out = asyncio.run(handler.handler({"ticket_id": "T-101"}))
report(out["content"][0]["text"] == "ran get_ticket" and out["is_error"] is False, "tool wrapper returns MCP-formatted results")

async def ask(answer):
    sdk.input = lambda prompt="": answer            # fake the keyboard
    return await sdk.approve("mcp__tickets__update_ticket_status", {"ticket_id": "T-101"}, None)
r1, r2 = asyncio.run(ask("y")), asyncio.run(ask("n"))
report(r1.behavior == "allow" and r2.behavior == "deny" and "REJECTED" in r2.message, "approval callback allows on y and denies on n")
r3 = asyncio.run(sdk.approve("Bash", {"command": "rm -rf /"}, None))
report(r3.behavior == "deny", "any other tool is denied by default")
