"""Runs the questions without and with prompt caching and writes results.md."""
import json, os, sys
from pathlib import Path
import rag_agent

N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
QUESTIONS = json.loads((Path(__file__).parent / "questions.json").read_text())[:N]
PRICE_IN, PRICE_OUT = os.getenv("PRICE_IN"), os.getenv("PRICE_OUT")  # optional: $ per million tokens
NOT_FOUND = ("could not find", "couldn't find", "not find", "no information", "not in the knowledge")


def correct(q, answer):
    a = answer.lower()
    return any(p in a for p in NOT_FOUND) if q["expected"] == "NOT_FOUND" else q["expected"].lower() in a


def run(use_cache):
    rows = []
    for q in QUESTIONS:
        print(f"[{'cached' if use_cache else 'uncached'}] {q['id']}: {q['question']}")
        r = rag_agent.ask(q["question"], use_cache=use_cache, user=None)
        r["correct"] = correct(q, r["answer"])
        rows.append(r)
    return rows


def summarise(rows):
    n = len(rows)
    s = lambda key: sum(r["usage"].get(key, 0) for r in rows)
    fresh, write, read, out = s("input_tokens"), s("cache_creation_input_tokens"), s("cache_read_input_tokens"), s("output_tokens")
    equiv = fresh + 1.25 * write + 0.10 * read  # input cost in "normal input tokens" (5-minute cache pricing)
    m = {"requests": n, "input_tokens_fresh": fresh, "cache_write_tokens": write, "cache_read_tokens": read,
         "output_tokens": out, "input_cost_equiv_tokens": round(equiv), "avg_latency_s": round(sum(r["seconds"] for r in rows) / n, 2),
         "avg_steps": round(sum(r["steps"] for r in rows) / n, 1), "accuracy": f"{sum(r['correct'] for r in rows)}/{n}",
         "citations_ok": sum(r["citations_ok"] for r in rows), "citations_bad": sum(r["citations_bad"] for r in rows)}
    if PRICE_IN and PRICE_OUT:
        m["cost_usd"] = round((equiv * float(PRICE_IN) + out * float(PRICE_OUT)) / 1e6, 4)
    return m


uncached = summarise(run(False))
cached = summarise(run(True))
if cached["cache_write_tokens"] + cached["cache_read_tokens"] == 0:
    print("\nWARNING: nothing was cached. The static prefix is probably below the model's minimum cacheable length. "
          "Add more static context (longer instructions or examples) and re-run.")

keys = list(uncached)
lines = ["| Metric | Uncached | Cached |", "|---|---|---|"] + [f"| {k} | {uncached[k]} | {cached[k]} |" for k in keys]
saving = 1 - cached["input_cost_equiv_tokens"] / max(uncached["input_cost_equiv_tokens"], 1)
lines.append(f"\nInput cost saving from caching: {saving:.0%} (cache write = 1.25x, cache read = 0.1x of normal input price)")
Path(__file__).with_name("results.md").write_text("\n".join(lines), encoding="utf-8")
print("\n" + "\n".join(lines))
