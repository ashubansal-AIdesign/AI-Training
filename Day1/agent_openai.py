"""Same loop on the OpenAI Responses API."""
import json, os
from openai import OpenAI
from tools import SPECS, run_tool

MODEL = os.getenv("OPENAI_MODEL", "gpt-5.6")
MAX_STEPS = 10
TOOLS = [{"type": "function", "name": n, "description": d, "parameters": s}
         for n, d, s in SPECS]
client = OpenAI()  # reads OPENAI_API_KEY

def run(items):
    for _ in range(MAX_STEPS):
        reply = client.responses.create(model=MODEL, tools=TOOLS, input=items)
        items += reply.output
        calls = [i for i in reply.output if i.type == "function_call"]
        if not calls:
            return reply.output_text
        for call in calls:
            try:
                output, _ = run_tool(call.name, json.loads(call.arguments))
            except json.JSONDecodeError as e:
                output = f"Bad arguments: {e}"
            print(f"  [tool] {call.name}({call.arguments}) -> {output}")
            items.append({"type": "function_call_output",
                          "call_id": call.call_id, "output": output})
    return "Stopped: step limit reached."

if __name__ == "__main__":
    history = []
    while (question := input("\nYou: ").strip()) not in ("", "exit"):
        history.append({"role": "user", "content": question})
        print("Agent:", run(history))
