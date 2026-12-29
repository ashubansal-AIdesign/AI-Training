"""The four roles: planner (orchestrator), searcher, analyst, writer. Each is a prompt plus one call."""
import re

import llm

PLAN_TOOL = {"name": "submit_plan", "description": "Submit the research plan.", "input_schema": {
    "type": "object", "required": ["subquestions"], "properties": {
        "subquestions": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "string"}},
        "rationale": {"type": "string"}}}}

ANALYSIS_TOOL = {"name": "submit_analysis", "description": "Submit the analysis of the findings.", "input_schema": {
    "type": "object", "required": ["claims", "gaps"], "properties": {
        "claims": {"type": "array", "items": {"type": "object", "required": ["claim", "sources"], "properties": {
            "claim": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]}}}},
        "conflicts": {"type": "array", "items": {"type": "string"}},
        "gaps": {"type": "array", "maxItems": 3, "items": {"type": "string"}}}}}

PLANNER = """ROLE: PLANNER (the orchestrator). You decompose a research question for parallel specialist searchers.
Rules:
- Write self-contained sub-questions. Each must name the entities, time frame and what to find, because searchers cannot see the original question.
- Sub-questions must cover DIFFERENT ground. Never write two that would run the same search.
- Scale effort to the question: a simple fact needs 1 sub-question, a comparison 2-3, a broad topic 4. Never more than 4.
- In follow-up mode you are given gaps from the analyst. Write at most 2 NEW sub-questions that close those gaps, and never repeat earlier ones."""

SEARCHER = """ROLE: SEARCHER (a specialist subagent). Answer ONE sub-question using the web_search tool (at most 3 searches).
Output 3-6 bullet findings. Each bullet is one factual statement followed by the source URL in parentheses, for example:
- The market grew 12% in 2025 (https://example.com/report)
Use only URLs that appeared in your search results. If you cannot find reliable evidence, say so in one bullet with no URL."""

ANALYST = """ROLE: ANALYST. You receive findings from several searchers. Produce:
- claims: the distinct factual claims, each with the exact source URLs from the findings that support it, and a confidence level.
- conflicts: places where sources disagree.
- gaps: up to 3 missing facts that would materially change the answer (none if the findings are sufficient).
Use only the findings. Never add outside knowledge and never invent URLs."""

WRITER = """ROLE: WRITER. Write a research report from the numbered claims you are given.
Rules: use only these claims; cite with the number in square brackets like [2] after each statement; never cite a number that
is not in the list; do not write a sources section (it is added automatically). Structure: a short summary, key findings,
then a Limitations section covering conflicts, gaps and any note about stopped research. Be concise."""

URL = re.compile(r"https?://[^\s)>\]\"']+")


def plan(budget, question, gaps=None, earlier=None):
    if gaps:
        user = (f"FOLLOW-UP MODE.\nOriginal question: {question}\nGaps to close:\n- " + "\n- ".join(gaps) +
                "\nSub-questions already researched:\n- " + "\n- ".join(earlier or []))
    else:
        user = f"Question: {question}"
    return llm.call(budget, "planner", PLANNER, user, schema_tool=PLAN_TOOL, max_tokens=600).data or {"subquestions": []}


def search(budget, subquestion):
    """Runs one searcher. URLs that are not in the real search results are dropped (hallucinated citations)."""
    res = llm.call(budget, "searcher", SEARCHER, subquestion, search_uses=3, max_tokens=1200)
    real = {s["url"].rstrip(".,;") for s in res.sources}
    bullets, dropped = [], 0
    for line in res.text.splitlines():
        line = line.strip().lstrip("-*0123456789. ").strip()
        urls = [u.rstrip(".,;") for u in URL.findall(line)]
        good = [u for u in urls if u in real]
        if not urls:
            continue                         # a "found nothing" line carries no claim
        if not good:
            dropped += 1                     # every cited URL was invented
            continue
        bullets.append({"text": URL.sub("", line).replace("()", "").strip(" ()"), "urls": good})
    return {"subquestion": subquestion, "bullets": bullets, "dropped": dropped}


def _findings_text(findings):
    parts = []
    for f in findings:
        parts.append(f"Sub-question: {f['subquestion']}")
        parts += [f"- {b['text']} [{', '.join(b['urls'])}]" for b in f["bullets"]] or ["- (no usable findings)"]
    return "\n".join(parts)


def analyse(budget, findings):
    return llm.call(budget, "analyst", ANALYST, _findings_text(findings), schema_tool=ANALYSIS_TOOL, max_tokens=1500).data or {}


def claims_from_findings(findings):
    """Fallback when the analyst could not run (for example the budget ran out): use the raw bullets as claims."""
    return [{"claim": b["text"], "sources": b["urls"], "confidence": "low"} for f in findings for b in f["bullets"]]


def write(budget, question, analysis, findings, note=""):
    claims = analysis.get("claims") or claims_from_findings(findings)
    urls = []
    for c in claims:
        for u in c.get("sources", []):
            if u not in urls:
                urls.append(u)
    numbered = "\n".join(f"{i}. {c['claim']} " + "".join(f"[{urls.index(u) + 1}]" for u in c.get("sources", []) if u in urls)
                         for i, c in enumerate(claims, 1))
    user = (f"Question: {question}\n\nClaims (cite the bracketed source numbers):\n{numbered}\n\n"
            f"Conflicts: {analysis.get('conflicts') or 'none'}\nGaps: {analysis.get('gaps') or 'none'}\n"
            + (f"NOTE FOR LIMITATIONS: {note}\n" if note else ""))
    body = llm.call(budget, "writer", WRITER, user, max_tokens=1500).text.strip()
    bad = sorted({int(n) for n in re.findall(r"\[(\d+)\]", body) if int(n) > len(urls)})
    sources = "\n".join(f"[{i}] {u}" for i, u in enumerate(urls, 1))
    return {"report": f"{body}\n\n## Sources\n{sources}\n", "bad_citations": bad, "n_sources": len(urls)}


def plain_report(question, analysis, findings, note):
    """Last-resort report that needs no model call: used when even the writer's reserve is gone."""
    claims = analysis.get("claims") or claims_from_findings(findings)
    urls = list(dict.fromkeys(u for c in claims for u in c.get("sources", [])))
    lines = [f"# {question}", "", "Unsynthesised findings (the budget ran out before a report could be written).", ""]
    lines += [f"- {c['claim']} " + "".join(f"[{urls.index(u) + 1}]" for u in c.get("sources", []) if u in urls) for c in claims]
    lines += ["", f"## Limitations\n{note or 'Budget exhausted.'}", "", "## Sources"] + [f"[{i}] {u}" for i, u in enumerate(urls, 1)]
    return {"report": "\n".join(lines) + "\n", "bad_citations": [], "n_sources": len(urls)}
