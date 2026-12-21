"""Raw agent loop on the Claude Messages API."""
import os
import anthropic
from tools import SPECS, run_tool

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
MAX_STEPS = 10
TOOLS = [{"name": n, "description": d, "input_schema": s} for n, d, s in SPECS]
client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY

def run(messages):
    for _ in range(MAX_STEPS):
        reply = client.messages.create(model=MODEL, max_tokens=4096,
                                       tools=TOOLS, messages=messages)
        messages.append({"role": "assistant", "content": reply.content})
        if reply.stop_reason != "tool_use":
            text = "".join(b.text for b in reply.content if b.type == "text")
            return text if reply.stop_reason == "end_turn" else f"{text}\n[stopped: {reply.stop_reason}]"
        results = []
        for block in reply.content:
            if block.type == "tool_use":
                output, failed = run_tool(block.name, block.input)
                print(f"  [tool] {block.name}({block.input}) -> {output}")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": output, "is_error": failed})
        messages.append({"role": "user", "content": results})
    return "Stopped: step limit reached."

if __name__ == "__main__":
    history = []
    while (question := input("\nYou: ").strip()) not in ("", "exit"):
        history.append({"role": "user", "content": question})
        print("Agent:", run(history))
