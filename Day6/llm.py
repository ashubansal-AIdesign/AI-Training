"""One wrapper for every model call, so budget checks, usage accounting and source capture live in one place."""
import os
from dataclasses import dataclass, field

import anthropic

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
SEARCH_TOOL = os.getenv("WEB_SEARCH_TOOL", "web_search_20250305")
MAX_CONTINUATIONS = 3  # how many times a paused search turn may be resumed
_client = None


def get_client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


@dataclass
class Result:
    text: str = ""
    data: dict | None = None            # structured output from a schema tool call
    sources: list = field(default_factory=list)  # pages the search tool actually returned


def call(budget, agent, system, user, *, max_tokens=1500, schema_tool=None, search_uses=0):
    """schema_tool provides structured output. search_uses > 0 enables web search with that many searches max."""
    budget.check(agent)
    kwargs, tools = {}, []
    if schema_tool:
        tools.append(schema_tool)
        kwargs["tool_choice"] = {"type": "auto"}
        system += f"\nYou must submit your response using the {schema_tool['name']} tool."
    if search_uses:
        tools.append({"type": SEARCH_TOOL, "name": "web_search", "max_uses": search_uses})
    if tools:
        kwargs["tools"] = tools
    messages = [{"role": "user", "content": user}]
    out = Result()
    for _ in range(MAX_CONTINUATIONS + 1):
        r = get_client().messages.create(model=MODEL, max_tokens=max_tokens, system=system, messages=messages, **kwargs)
        budget.record(agent, r.usage)
        for b in r.content:
            if b.type == "text":
                out.text += b.text
            elif b.type == "tool_use" and schema_tool and b.name == schema_tool["name"]:
                out.data = b.input
            elif b.type == "web_search_tool_result" and isinstance(b.content, list):
                out.sources += [{"title": x.title, "url": x.url} for x in b.content]
        if r.stop_reason != "pause_turn":
            break
        budget.check(agent)  # a long search turn was paused; re-check the budget before resuming it
        messages.append({"role": "assistant", "content": r.content})
    return out
