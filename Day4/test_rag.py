"""Offline tests (no API key needed): corpus, retrieval, citation checker, memory, Qdrant, agent loop."""
import json, os, shutil, tempfile
from pathlib import Path
from types import SimpleNamespace as NS

import memory, rag_agent
from retriever import BM25Retriever, VectorRetriever, hash_embedder, load_docs

def report(ok, label, extra=""):
    print(f"{'PASS' if ok else 'FAIL'}  {label}  {extra}")

docs = load_docs()
report(len(docs) == 200, "corpus has 200 documents", f"({len(docs)})")

# --- retrieval: raw question vs rewritten multi-hop searches ---
import re
qs = json.loads(Path("questions.json").read_text())
bm25 = BM25Retriever(docs)
raw = [(q, q["gold_docs"][0] in {h["doc_id"] for h in bm25.search(q["question"], 5)}) for q in qs if q["gold_docs"]]
multi = [hit for q, hit in raw if q["type"] == "multi-hop"]
print(f"      raw question as the query: {sum(h for _, h in raw)}/{len(raw)} found the first gold doc; "
      f"multi-hop only {sum(multi)}/{len(multi)}. This is why the agent must rewrite queries.")
ok = True
for q in [q for q in qs if q["type"] == "multi-hop"]:
    first, second = q["gold_docs"]
    title = docs[first].splitlines()[0]                        # hop 1: search by exact name (what a rewrite does)
    found = {h["doc_id"] for h in bm25.search(title, 5)}
    team = re.search(r"(?:Supported by|Resolved by): (Team \w+)", docs[first]).group(1)   # the model reads this in the result
    ok &= first in found and second in {h["doc_id"] for h in bm25.search(team, 3)}          # hop 2
report(ok, "rewritten 2-hop searches find both gold documents for every multi-hop question")

# --- citation checker ---
seen = {"PROD-004": "Pro tier price: $540 per month."}
good, bad = rag_agent.check_citations('Costs $540 [PROD-004: "Pro tier price: $540 per month."]', seen)
report(len(good) == 1 and not bad, "valid citation passes")
good, bad = rag_agent.check_citations('Costs $5 [PROD-004: "Pro tier price: $5 per month."]', seen)
report(len(bad) == 1, "wrong quote fails")
good, bad = rag_agent.check_citations('Lead is X [TEAM-001: "Team lead: X"]', seen)
report(len(bad) == 1, "citation to a document that was never retrieved fails")

# --- memory ---
memory.FILE = Path(tempfile.mkdtemp()) / "m.json"
memory.save("ana", "prefers short answers")
memory.save("ana", "prefers short answers")
report(memory.load("ana") == ["prefers short answers"] and memory.load("bob") == [], "memory saves, dedupes and separates users")

# --- Qdrant plumbing with fake embeddings ---
path = tempfile.mkdtemp()
vec = VectorRetriever(docs, embed=hash_embedder(), path=path)
top = [h["doc_id"] for h in vec.search("Team Orion support hours", 5)]
report("TEAM-001" in top, "Qdrant retriever returns the right team document", f"({top[:3]})")
vec.client.close(); shutil.rmtree(path, ignore_errors=True)

# --- agent loop with a scripted fake Claude: bad citation first, then a fixed one ---
def reply(blocks, stop, usage=(100, 10, 0, 500)):
    u = NS(input_tokens=usage[0], output_tokens=usage[1], cache_creation_input_tokens=usage[2], cache_read_input_tokens=usage[3])
    return NS(content=blocks, stop_reason=stop, usage=u)

team_doc = docs["TEAM-001"].splitlines()[2]  # "Team lead: ..."
script = iter([
    reply([NS(type="tool_use", id="t1", name="search_docs", input={"query": "Team Orion"})], "tool_use"),
    reply([NS(type="text", text='Lead is X [TEAM-001: "Team lead: Nobody"]')], "end_turn"),
    reply([NS(type="text", text=f'Done [TEAM-001: "{team_doc}"]')], "end_turn"),
])
calls = []
class FakeMessages:
    def create(self, **kw):
        calls.append(kw["system"][0].get("cache_control"))
        return next(script)
rag_agent._client = NS(messages=FakeMessages())
res = rag_agent.ask("Who leads Team Orion?", use_cache=True)
report(res["fixed"] == 1 and res["citations_ok"] == 1 and res["citations_bad"] == 0, "agent repairs a bad citation after the check")
report(res["usage"]["cache_read_input_tokens"] == 1500, "usage is summed across steps", f"({res['usage']['cache_read_input_tokens']})")
report(all(c == {"type": "ephemeral"} for c in calls), "cache_control is set when use_cache=True")
calls.clear(); script = iter([reply([NS(type="text", text="hi")], "end_turn")])
rag_agent.ask("hello", use_cache=False)
report(calls == [None], "cache_control is absent when use_cache=False")
print(f"\nSystem prompt size: ~{len(rag_agent.SYSTEM) // 4} tokens (estimate)")
