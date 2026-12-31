"""LLM-as-judge for faithfulness: is every claim in the answer supported by the documents the agent retrieved?
Code graders check the value; the judge catches *extra* claims the documents do not support."""
import os

import rag_agent
import tracing

JUDGE_MODEL = os.getenv("JUDGE_MODEL", rag_agent.MODEL)
RUBRIC = """You are grading ONE criterion: FAITHFULNESS.
PASS: every factual statement in the answer is supported by the documents shown.
FAIL: the answer states a fact that contradicts the documents, or adds a fact that does not appear in them.
UNKNOWN: the documents are not enough to decide.
Ignore style and length. Judge only support by the documents. Call submit_verdict exactly once."""
VERDICT_TOOL = {"name": "submit_verdict", "description": "Submit the faithfulness verdict.", "input_schema": {
    "type": "object", "required": ["verdict", "reason"], "properties": {
        "verdict": {"type": "string", "enum": ["pass", "fail", "unknown"]}, "reason": {"type": "string"}}}}


@tracing.span("judge_faithfulness")
def judge_docs(question, answer, docs):
    """docs: {doc_id: text}. Returns {"verdict": ..., "reason": ...}."""
    body = "\n\n".join(f"[{i}]\n{t}" for i, t in docs.items()) or "(no documents)"
    messages = [{"role": "user", "content": f"Question: {question}\n\nDocuments:\n{body}\n\nAnswer to grade:\n{answer}"}]
    for attempt in range(2):                                   # forced tool choice is rejected by some models: ask, then retry once
        r = rag_agent.get_client().messages.create(model=JUDGE_MODEL, max_tokens=800, system=RUBRIC, tools=[VERDICT_TOOL], messages=messages)
        for b in r.content:
            if b.type == "tool_use" and b.name == "submit_verdict":
                return {"verdict": b.input.get("verdict", "unknown"), "reason": b.input.get("reason", "")}
        messages += [{"role": "assistant", "content": r.content}, {"role": "user", "content": "Call submit_verdict now."}]
    return {"verdict": "unknown", "reason": "judge did not return a verdict"}


def judge_faithfulness(question, answer, retrieved_ids):
    docs = {d: rag_agent.DOCS[d] for d in retrieved_ids[:8] if d in rag_agent.DOCS}
    return judge_docs(question, answer, docs)
