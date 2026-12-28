"""Counts code lines (no blanks, no comments) of each agent so you can fill in the comparison matrix."""
from pathlib import Path

FILES = {"Day 2 raw loop": "../day2/agent.py", "LangGraph": "langgraph_agent.py", "Claude Agent SDK": "claude_sdk_agent.py"}

def loc(path):
    p = Path(__file__).parent / path
    if not p.exists():
        return None
    return sum(1 for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#"))

print(f"{'Implementation':<20}{'Code lines':>12}")
for name, f in FILES.items():
    n = loc(f)
    print(f"{name:<20}{n if n is not None else 'file not found':>12}")
print("\nShared tools.py is excluded: all three use the same Day 2 tools.")
