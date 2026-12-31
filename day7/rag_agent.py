"""Agentic RAG: query rewriting, multi-hop search, citation checking, persistent memory, prompt caching."""
import json, os, re, time
from collections import Counter
from pathlib import Path

import anthropic
import memory
import tracing
from retriever import get_retriever, load_docs

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
MAX_STEPS = 12
ROOT = Path(__file__).parent
DOCS = load_docs()
RETRIEVER = get_retriever(DOCS)
_client = None

SYSTEM = """You answer questions about a company using its knowledge base of 200 documents.

RULES
1. Always use search_docs before answering. Never answer from your own knowledge.
2. Rewrite vague questions into specific searches that use exact product, team, policy or incident names from the document map below.
3. Multi-hop questions need several searches, one per hop. Example: "Who leads the team that supports Aurora Cloud?" needs (a) search "Aurora Cloud" to find the supporting team, then (b) search that team's name to find its lead.
4. If a search returns nothing useful, rewrite the query with different words and search again. Stop after a few attempts.
5. Cite every factual claim in this exact format: [DOC_ID: "exact quote of up to 12 words copied from that document"]. Example: [PROD-004: "Pro tier price: $540 per month."]. Quotes are machine-checked against the document text, so copy them exactly.
6. If the documents do not contain the answer, say "I could not find that in the knowledge base." Do not guess.
7. If the user states a lasting preference (language, length, format), call save_memory with a short fact.
8. Keep answers short: the answer first, then the citations.

WORKED EXAMPLES
Question: "What is the Pro price of Aurora Cloud?"
  Search "Aurora Cloud" -> read the product document -> answer with a citation to its price line.
Question: "Which team resolved INC-1010 and when are they available?"
  Search "INC-1010" -> note the team named after "Resolved by" -> search that team's name -> answer with citations to both documents.
Question: "How many incidents affected Beacon Edge?"
  Search "Beacon Edge" with k=8, count only incident documents (IDs starting INC) whose "Product affected" line names Beacon Edge, and cite each one.
Question: "What is our refund window for Enterprise customers?"
  Search "Refund policy Enterprise plan" -> answer from the single policy document.
Question: "What is the CEO's home address?"
  Search once or twice; nothing relevant exists, so reply "I could not find that in the knowledge base."
Bad habits to avoid: answering before searching, citing a document you did not retrieve, paraphrasing inside a quotation, and repeating the same search with identical words.

DOCUMENT MAP (titles only; search to read the contents)
"""
SYSTEM += (ROOT / "corpus_map.md").read_text(encoding="utf-8")

TOOLS = [
    {"name": "search_docs",
     "description": "Search the 200-document knowledge base. Returns the top matching documents with their full text. "
                    "Use specific names and IDs. Call it again for each hop of a multi-hop question.",
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "Specific search words, e.g. 'Aurora Cloud' or 'Team Orion'."},
         "k": {"type": "integer", "minimum": 1, "maximum": 8, "description": "Documents to return. Default 4."}},
         "required": ["query"]}},
    {"name": "save_memory",
     "description": "Save one lasting fact about the user's preferences for future sessions.",
     "input_schema": {"type": "object", "properties": {"fact": {"type": "string"}}, "required": ["fact"]}},
]
USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def get_client():
    global _client
    if _client is None:
        _client = tracing.wrap_client(anthropic.Anthropic())
    return _client


def build_system(use_cache, user):
    first = {"type": "text", "text": SYSTEM}
    if use_cache:
        first["cache_control"] = {"type": "ephemeral"}  # caches tools + this block
    blocks = [first]
    facts = memory.load(user) if user else []
    if facts:  # dynamic text goes AFTER the cached block so it never breaks the cache
        blocks.append({"type": "text", "text": "KNOWN USER PREFERENCES: " + "; ".join(facts)})
    return blocks


@tracing.tool("tool")
def run_tool(name, args, seen, user):
    try:
        if name == "search_docs":
            hits = RETRIEVER.search(args["query"], int(args.get("k", 4)))
            seen.update({h["doc_id"]: h["text"] for h in hits})
            return json.dumps([{"doc_id": h["doc_id"], "text": h["text"]} for h in hits]) if hits else \
                "No documents matched. Rewrite the query with different or more specific words.", False
        if name == "save_memory":
            if not user:
                return "Memory is disabled in this session.", True
            return f"Saved. Known facts: {memory.save(user, args['fact'])}", False
        return f"Unknown tool '{name}'.", True
    except (KeyError, TypeError, ValueError) as e:
        return f"Bad arguments for {name}: {e}", True


def _norm(s):
    return re.sub(r"\s+", " ", s.lower()).strip()


def check_citations(answer, seen):
    """Return (verified, failed). A citation passes only if the doc was retrieved and the quote is in its text."""
    good, bad = [], []
    for doc_id, quote in re.findall(r'\[([A-Z]+-\d+):\s*"([^"]+)"\]', answer):
        ok = doc_id in seen and _norm(quote) in _norm(seen[doc_id])
        (good if ok else bad).append(f'{doc_id}: "{quote}"')
    return good, bad


@tracing.generation("claude.messages.create")
def _create(**kwargs):
    r = get_client().messages.create(**kwargs)
    tracing.record_usage(kwargs.get("model"), r.usage)
    return r


@tracing.span("rag_agent.ask")
def ask(question, history=None, use_cache=True, user=None):
    """Answer one question. Returns the answer, usage, latency, steps, citation results and the trajectory
    (which searches were run and which documents came back), which the evals grade."""
    messages = list(history or []) + [{"role": "user", "content": question}]
    seen, usage, fixes, t0, searches, tool_errors = {}, Counter(), 0, time.time(), [], 0
    system = build_system(use_cache, user)
    for step in range(1, MAX_STEPS + 1):
        r = _create(model=MODEL, max_tokens=2048, system=system, tools=TOOLS, messages=messages)
        for key in USAGE_KEYS:
            usage[key] += getattr(r.usage, key, 0) or 0
        messages.append({"role": "assistant", "content": r.content})
        if r.stop_reason == "tool_use":
            results = []
            for b in r.content:
                if b.type == "tool_use":
                    out, failed = run_tool(b.name, b.input, seen, user)
                    tool_errors += failed
                    if b.name == "search_docs":
                        searches.append(str(b.input.get("query", "")))
                    print(f"  [step {step}] {b.name}({b.input}) -> {out[:80]}")
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": out, "is_error": failed})
            messages.append({"role": "user", "content": results})
            continue
        answer = "".join(b.text for b in r.content if b.type == "text")
        good, bad = check_citations(answer, seen)
        if bad and fixes < 1:  # self-check: send failures back once so the model can repair its answer
            fixes += 1
            print(f"  [citation check failed: {bad}] asking the model to fix")
            messages.append({"role": "user", "content": "Citation check failed for: " + "; ".join(bad) +
                             ". Search again if needed, then re-answer using only exact quotes from retrieved documents."})
            continue
        return {"answer": answer, "usage": dict(usage), "seconds": round(time.time() - t0, 2), "steps": step,
                "citations_ok": len(good), "citations_bad": len(bad), "fixed": fixes,
                "searches": searches, "retrieved": list(seen), "tool_errors": tool_errors}
    return {"answer": "Stopped: step limit reached.", "usage": dict(usage), "seconds": round(time.time() - t0, 2),
            "steps": MAX_STEPS, "citations_ok": 0, "citations_bad": 0, "fixed": fixes,
            "searches": searches, "retrieved": list(seen), "tool_errors": tool_errors}


def compact(history, keep=4):
    """Context budgeting: summarise old turns so the conversation stays small."""
    if len(history) <= keep * 2:
        return history
    old, recent = history[:-keep * 2], history[-keep * 2:]
    text = "\n".join(f"{m['role']}: {m['content']}" for m in old)
    r = get_client().messages.create(model=MODEL, max_tokens=500, messages=[{"role": "user", "content":
        "Summarise this conversation in under 120 words. Keep names, IDs and facts:\n" + text}])
    summary = "".join(b.text for b in r.content if b.type == "text")
    return [{"role": "user", "content": "Summary of earlier conversation: " + summary},
            {"role": "assistant", "content": "Understood."}] + recent


if __name__ == "__main__":
    user = os.getenv("USER_NAME", "demo")
    print(f"Loaded {len(DOCS)} docs. Memory for '{user}': {memory.load(user)}")
    history = []
    while (q := input("\nYou: ").strip()) not in ("", "exit"):
        res = ask(q, history, user=user)
        print("Agent:", res["answer"])
        print(f"  ({res['steps']} steps, {res['seconds']}s, citations verified {res['citations_ok']}/{res['citations_ok'] + res['citations_bad']}, usage {res['usage']})")
        history = compact(history + [{"role": "user", "content": q}, {"role": "assistant", "content": res["answer"]}])
