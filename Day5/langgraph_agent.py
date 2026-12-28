"""The Day 2 ticket agent rebuilt as a LangGraph state graph, with a human approval step for writes."""
import os

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command, interrupt

from tools import SPECS, run_tool

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
WRITE_TOOLS = {"update_ticket_status", "add_ticket_comment"}  # these need a human OK
SYSTEM = ("You are a support assistant with access to a ticketing system and CRM. Never invent data; use the tools. "
          "If a tool returns an error, read it and fix your arguments, or tell the user if the service is unavailable. "
          "If a change is REJECTED by the reviewer, do not retry it; tell the user it was not made.")
_llm = None


def get_llm():
    global _llm
    if _llm is None:  # built lazily so importing this file never needs an API key
        _llm = ChatAnthropic(model=MODEL, max_tokens=2048).bind_tools(SPECS)  # Day 2 tool specs work unchanged
    return _llm


class State(MessagesState):          # messages: the conversation (a built-in reducer appends new ones)
    approvals: dict                   # tool_call_id -> True/False, filled by the review node


def agent(state: State):
    reply = get_llm().invoke([SystemMessage(SYSTEM)] + state["messages"])
    return {"messages": [reply], "approvals": {}}


def route(state: State):
    return "review" if state["messages"][-1].tool_calls else END


def review(state: State):
    """Pause for a human on every write call. This node must have NO side effects: on resume it re-runs from the top."""
    approvals = {}
    for call in state["messages"][-1].tool_calls:
        if call["name"] in WRITE_TOOLS:
            answer = interrupt({"tool": call["name"], "args": call["args"]})
            approvals[call["id"]] = answer == "approve"
    return {"approvals": approvals}


def execute(state: State):
    """Runs the tools. Side effects live here, AFTER approval, so a resume can never run them twice."""
    out = []
    for call in state["messages"][-1].tool_calls:
        if state.get("approvals", {}).get(call["id"]) is False:
            out.append(ToolMessage(content="REJECTED by the human reviewer. Do not retry.",
                                   tool_call_id=call["id"], status="error"))
            continue
        text, failed = run_tool(call["name"], call["args"])
        print(f"  [tool] {call['name']}({call['args']}) -> {'ERROR: ' if failed else ''}{text[:100]}")
        out.append(ToolMessage(content=text, tool_call_id=call["id"], status="error" if failed else "success"))
    return {"messages": out}


def build_graph(checkpointer=None):
    g = StateGraph(State)
    g.add_node("agent", agent)
    g.add_node("review", review)
    g.add_node("execute", execute)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route, ["review", END])
    g.add_edge("review", "execute")
    g.add_edge("execute", "agent")
    return g.compile(checkpointer=checkpointer or InMemorySaver())  # the checkpointer is what makes interrupts possible


def final_text(message):
    c = message.content
    return c if isinstance(c, str) else "".join(b.get("text", "") for b in c if isinstance(b, dict))


def main():
    graph = build_graph()
    config = {"configurable": {"thread_id": "cli"}, "recursion_limit": 25}  # recursion_limit = step cap
    while (q := input("\nYou: ").strip()) not in ("", "exit"):
        result = graph.invoke({"messages": [("user", q)]}, config)
        while result.get("__interrupt__"):  # the graph is paused, waiting for a human
            req = result["__interrupt__"][0].value
            ok = input(f"\nAPPROVE {req['tool']} {req['args']}? [y/n] ").strip().lower().startswith("y")
            result = graph.invoke(Command(resume="approve" if ok else "reject"), config)
        print("Agent:", final_text(result["messages"][-1]))


if __name__ == "__main__":
    main()
