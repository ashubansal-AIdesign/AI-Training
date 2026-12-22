"""Day 2 agent: Claude + 5 tools + error handling."""
import os
import anthropic
from tools import SPECS, run_tool

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
MAX_STEPS = 10
SYSTEM = ("You are a support assistant with access to a ticketing system and CRM. "
          "Never invent data; use the tools. If a tool returns an error, read it: fix your "
          "arguments and retry once, or tell the user if the service is unavailable.")
client = anthropic.Anthropic()

def run(messages):
    for step in range(MAX_STEPS):
        reply = client.messages.create(model=MODEL, max_tokens=4096, system=SYSTEM,
                                       tools=SPECS, messages=messages)
        messages.append({"role": "assistant", "content": reply.content})
        if reply.stop_reason != "tool_use":
            return "".join(b.text for b in reply.content if b.type == "text")
        results = []  # parallel calls: every result goes back in ONE user message
        for block in reply.content:
            if block.type == "tool_use":
                output, failed = run_tool(block.name, block.input)
                print(f"  [step {step + 1}] {block.name}({block.input}) -> {'ERROR: ' if failed else ''}{output[:120]}")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": output, "is_error": failed})
        messages.append({"role": "user", "content": results})
    return "Stopped: step limit reached."

if __name__ == "__main__":
    history = []
    while (q := input("\nYou: ").strip()) not in ("", "exit"):
        history.append({"role": "user", "content": q})
        print("Agent:", run(history))
