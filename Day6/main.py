"""Run the multi-agent research assistant:  python main.py "your question" """
import json
import sys
import time
from pathlib import Path

from graph import research

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or input("Research question: ")
    t0 = time.time()
    run = research(question)
    res, budget, state = run["result"], run["budget"], run["state"]
    print("\n" + res["report"])
    print("--- run summary ---")
    print(f"sub-questions researched ({len(state.get('seen', []))}):")
    for q in state.get("seen", []):
        print("  -", q)
    print(f"rounds: {state.get('round')} | stopped early: {res['stopped_early'] or 'no'} | "
          f"bad citation numbers: {res['bad_citations'] or 'none'} | time: {time.time() - t0:.0f}s\n")
    print(budget.table())
    out = Path(__file__).parent / "runs"
    out.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (out / f"{stamp}.md").write_text(res["report"], encoding="utf-8")
    (out / f"{stamp}.json").write_text(json.dumps({
        "question": question, "seconds": round(time.time() - t0), "rounds": state.get("round"),
        "subquestions": state.get("seen"), "stopped_early": res["stopped_early"], "cost": budget.report()}, indent=2), encoding="utf-8")
    print(f"\nSaved runs/{stamp}.md and runs/{stamp}.json")
