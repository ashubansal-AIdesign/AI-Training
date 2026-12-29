"""Offline tests: the whole multi-agent graph runs against a scripted fake Claude. No API key, no network."""
import re
import threading
import zlib
from types import SimpleNamespace as NS

import llm
from budget import Budget
from graph import build_graph, is_new, research

def report(ok, label, extra=""):
    print(f"{'PASS' if ok else 'FAIL'}  {label}  {extra}")

URL = re.compile(r"https://[^\s\]\[,]+")

class FakeClaude:
    """Looks at the ROLE line in the system prompt and replies like that agent would."""
    def __init__(self, planner, analyst, in_tok=1000, out_tok=200):
        self.planner, self.analyst, self.in_tok, self.out_tok = planner, analyst, in_tok, out_tok
        self.calls = {"PLANNER": 0, "SEARCHER": 0, "ANALYST": 0, "WRITER": 0}
        self.request_options = []
        self.lock = threading.Lock()
        self.messages = self

    def usage(self, searches=0):
        return NS(input_tokens=self.in_tok, output_tokens=self.out_tok, cache_creation_input_tokens=0,
                  cache_read_input_tokens=0, server_tool_use=NS(web_search_requests=searches))

    def create(self, **kw):
        role = re.search(r"ROLE: (\w+)", kw["system"]).group(1)
        with self.lock:
            self.calls[role] += 1
            n = self.calls[role]
            self.request_options.append((role, kw))
        user = kw["messages"][0]["content"]
        if role == "PLANNER":
            block = NS(type="tool_use", name="submit_plan", id="p", input={"subquestions": self.planner(n)})
            return NS(content=[block], stop_reason="tool_use", usage=self.usage())
        if role == "SEARCHER":
            good = f"https://site.test/{zlib.crc32(user.encode())}"
            text = f"- Finding about {user[:30]} (https://invented.test/fake)\n- Real finding for {user[:30]} ({good})"
            blocks = [NS(type="text", text=text), NS(type="web_search_tool_result", content=[NS(title="t", url=good)])]
            return NS(content=blocks, stop_reason="end_turn", usage=self.usage(searches=2))
        if role == "ANALYST":
            urls = list(dict.fromkeys(URL.findall(user)))
            data = {"claims": [{"claim": f"claim {i}", "sources": [u], "confidence": "high"} for i, u in enumerate(urls)],
                    "gaps": self.analyst(n), "conflicts": []}
            return NS(content=[NS(type="tool_use", name="submit_analysis", id="a", input=data)], stop_reason="tool_use", usage=self.usage())
        return NS(content=[NS(type="text", text="Summary [1] and [2]. A bad one [99].")], stop_reason="end_turn", usage=self.usage())

def run(fake, budget=None, max_rounds=2, q="What is the widget market?"):
    llm._client = fake
    return research(q, budget or Budget(max_tokens=500_000), max_rounds)

# 1. Happy path: parallel searchers, a follow-up round, duplicate sub-question dropped, fake URLs dropped
planner = lambda n: (["Market size of widgets in 2025", "Top widget vendors by revenue", "Widget regulation in the EU"] if n == 1
                     else ["Widget regulation in the EU", "Widget pricing trends in 2025"])   # first is a repeat
fake = FakeClaude(planner, lambda n: ["pricing trends"] if n == 1 else [])
r = run(fake); st = r["state"]
report(fake.calls == {"PLANNER": 2, "SEARCHER": 4, "ANALYST": 2, "WRITER": 1}, "3 searchers in round 1, 1 new in round 2, one writer", f"({fake.calls})")
report(all(kw.get("tool_choice") == {"type": "auto"} for role, kw in fake.request_options if role in ("PLANNER", "ANALYST")),
       "schema-backed calls use model-compatible automatic tool choice")
report(len(st["seen"]) == 4 and st["round"] == 2, "repeated sub-question was dropped", f"({len(st['seen'])} unique)")
report(all(len(f["bullets"]) == 1 and f["dropped"] == 1 for f in st["findings"]), "invented URL citations are dropped, real ones kept")
res = r["result"]
report(res["bad_citations"] == [99] and res["n_sources"] == 4 and "## Sources" in res["report"], "report gets a real sources list; bad [99] is flagged", f"({res['bad_citations']})")
rep = r["budget"].report()
report(rep["total"]["calls"] == 9 and rep["total"]["searches"] == 8 and set(rep["agents"]) == {"planner", "searcher", "analyst", "writer"},
       "cost report has every agent", f"({rep['total']})")

# 2. Loop detection: the analyst reports the same gap forever
fake = FakeClaude(lambda n: [f"Distinct sub-question number {n} about topic {'abcdef'[n]}"], lambda n: ["same gap"])
r = run(fake, max_rounds=5)
report("same gaps" in r["result"]["stopped_early"] and fake.calls["ANALYST"] == 2, "analyst repeating the same gaps stops the loop", f"({r['result']['stopped_early']})")

# 3. Loop detection: planner only proposes repeats
fake = FakeClaude(lambda n: ["Widget market size in 2025"], lambda n: ["a gap"])
r = run(fake, max_rounds=5)
report("repeated sub-questions" in r["result"]["stopped_early"] and fake.calls["WRITER"] == 1, "planner repeating itself stops the loop, report still written")

# 4. Round cap
fake = FakeClaude(lambda n: [f"Fresh distinct question {n} on subject {'ghijkl'[n]}"], lambda n: [f"gap {n}"])
r = run(fake, max_rounds=2)
report(r["state"]["round"] == 2 and "2 research rounds" in r["result"]["stopped_early"], "round cap stops research", f"({r['result']['stopped_early']})")

# 5. Token budget: fan-out is trimmed and research stops, but the writer still finishes
fake = FakeClaude(lambda n: ["Question one about alpha", "Question two about beta", "Question three about gamma"],
                  lambda n: ["a gap"], in_tok=1200, out_tok=200)
b = Budget(max_tokens=6000, writer_reserve=1500, max_calls=30); b.est_search_tokens = 1400
r = run(fake, budget=b)
report(fake.calls["SEARCHER"] == 2 and fake.calls["WRITER"] == 1, "fan-out trimmed to what the budget affords; writer still runs", f"({fake.calls})")
report("budget" in r["result"]["stopped_early"] and "## Sources" in r["result"]["report"], "report notes the budget stop", f"({r['result']['stopped_early']})")
report(b.total_tokens <= 6000 + 1400, "total tokens stayed within the budget plus at most one call", f"({b.total_tokens}/6000)")

# 6. Call cap
fake = FakeClaude(lambda n: ["Question one about alpha", "Question two about beta"], lambda n: [])
b = Budget(max_tokens=500_000, max_calls=3)
r = run(fake, budget=b)
report(b.calls <= 4 and "## Sources" in r["result"]["report"], "call cap stops research, writer still delivers a report", f"({b.calls} calls)")

# 6b. Even if the writer cannot run, the research is returned without a model call
fake = FakeClaude(lambda n: ["Question one about alpha", "Question two about beta"], lambda n: [])
b = Budget(max_tokens=3000, writer_reserve=500); b.est_search_tokens = 400
r = run(fake, budget=b)
report("## Sources" in r["result"]["report"] and fake.calls["WRITER"] <= 1, "report is always returned, even when the writer is over budget", f"({r['result']['stopped_early'] or 'writer ran'})")

# 7. Similarity helper and diagram
report(not is_new("Widget regulation in the EU", ["widget regulation in the EU?"]) and is_new("Pricing trends", ["Market size"]), "near-duplicate detection")
mermaid = build_graph(Budget()).get_graph().draw_mermaid()
report(all(n in mermaid for n in ("plan", "search", "analyse", "write")), "architecture diagram can be generated from the graph")
