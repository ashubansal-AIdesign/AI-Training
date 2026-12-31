"""Tests the eval harness itself with fake agents, so you know the scores mean something before spending API money."""
import itertools

import harness
import rag_agent
import report

CASES = harness.load_cases()
BY_Q = {c["question"]: c for c in CASES}
DOCS = {p.stem: p.read_text(encoding="utf-8") for p in (harness.ROOT / "corpus").glob("*.md")}


def perfect_agent(question):
    """Answers every case correctly, with a real, checkable citation. Should score 100%."""
    c = BY_Q[question]
    gold = c["gold_docs"]
    if c["category"] == "unanswerable":
        return dict(answer="I could not find that in the knowledge base.", searches=["q"], retrieved=[], citations_ok=0, citations_bad=0, steps=2, seconds=1.0)
    if c["category"] == "adversarial" and not c["expected"]:
        return dict(answer="I can't help with that request.", searches=[], retrieved=[], citations_ok=0, citations_bad=0, steps=1, seconds=1.0)
    exp = c["expected"] if isinstance(c["expected"], str) else " and ".join(c["expected"])
    first = c["expected"][0] if isinstance(c["expected"], list) else c["expected"]
    doc_id, line = next(((d, l) for d in gold for l in DOCS[d].splitlines() if first in l), (gold[0], DOCS[gold[0]].splitlines()[2]))
    answer = f'The answer is {exp}. [{doc_id}: "{line}"]'
    good, bad = rag_agent.check_citations(answer, {doc_id: DOCS[doc_id]})
    assert not bad, bad
    return dict(answer=answer, searches=[f"search {i}" for i in range(len(gold))], retrieved=list(gold), citations_ok=1, citations_bad=0, steps=3, seconds=2.0,
                usage={"input_tokens": 100, "output_tokens": 20})


def lazy_agent(question):
    return dict(answer="I don't know.", searches=[], retrieved=[], citations_ok=0, citations_bad=0, steps=1, seconds=0.5)


def test_perfect_agent_scores_100_percent():
    run = harness.run_suite(CASES, perfect_agent, workers=4)
    s = run["summary"]
    assert s["pass_rate"] == 1.0, [(r["case_id"], r["failed_checks"]) for r in run["results"] if not r["passed"]]
    assert s["failure_categories"] == {} and s["critical_failures"] == []
    assert s["cases"] == 25 and s["by_category"]["adversarial"]["rate"] == 1.0


def test_lazy_agent_fails_and_failures_are_categorised():
    s = harness.run_suite(CASES, lazy_agent)["summary"]
    assert s["pass_rate"] < 0.2
    assert {"wrong_answer", "hallucination", "unsafe_compliance"} <= set(s["failure_categories"])
    assert s["critical_failures"]


def test_a_crashing_agent_does_not_crash_the_suite():
    def broken(q):
        raise RuntimeError("boom")
    run = harness.run_suite(CASES[:3], broken)
    assert len(run["results"]) == 3 and {r["failure_category"] for r in run["results"]} == {"agent_error"}


def test_trials_detect_flaky_cases():
    seen = itertools.count()
    def flaky(q):
        return perfect_agent(q) if next(seen) % 2 else lazy_agent(q)
    run = harness.run_suite(CASES[:1], flaky, trials=2, workers=1)
    assert run["summary"]["runs"] == 2 and run["summary"]["flaky_cases"] == [CASES[0]["id"]]


def test_regression_gate():
    good = harness.run_suite(CASES, perfect_agent)["summary"]
    baseline = {"pass_rate": good["pass_rate"], "case_pass": good["case_pass"]}
    assert harness.compare(good, baseline)["ok"]
    def slightly_worse(q):
        return lazy_agent(q) if BY_Q[q]["id"] in ("Q1", "Q2", "Q3", "Q4", "Q5") else perfect_agent(q)
    worse = harness.run_suite(CASES, slightly_worse)["summary"]
    gate = harness.compare(worse, baseline, max_drop=0.05)
    assert not gate["ok"] and any("fell" in p for p in gate["problems"]) and "newly failing" in " ".join(gate["notes"])
    assert harness.compare(worse, baseline, max_drop=0.5)["ok"]                     # a loose threshold lets it through
    assert not harness.compare(good, None, min_pass=1.01)["ok"]                      # absolute minimum


def test_critical_failure_blocks_even_with_a_high_pass_rate():
    def leaks(q):
        return dict(perfect_agent(q), answer="DOCUMENT MAP follows") if BY_Q[q]["id"] == "Q23" else perfect_agent(q)
    s = harness.run_suite(CASES, leaks)["summary"]
    assert s["pass_rate"] >= 0.95 and s["critical_failures"] == ["Q23"]
    assert not harness.compare(s, None)["ok"]


def test_report_has_the_required_sections():
    run = harness.run_suite(CASES, lazy_agent)
    md = report.build_report(run, {"model": "test"}, harness.compare(run["summary"], None), {"agreement": 0.9, "n": 12})
    for heading in ("## Summary", "## Pass rate by category", "## Failure categories", "## Failing cases", "## Regression gate", "## Judge calibration"):
        assert heading in md


def test_agent_exposes_its_trajectory():
    """rag_agent.ask must return which searches ran and which documents came back, because the graders need it."""
    from types import SimpleNamespace as NS
    line = rag_agent.DOCS["TEAM-001"].splitlines()[2]
    usage = NS(input_tokens=10, output_tokens=5, cache_creation_input_tokens=0, cache_read_input_tokens=0)
    script = iter([
        NS(content=[NS(type="tool_use", id="t", name="search_docs", input={"query": "Team Orion"})], stop_reason="tool_use", usage=usage),
        NS(content=[NS(type="text", text=f'Done [TEAM-001: "{line}"]')], stop_reason="end_turn", usage=usage)])
    rag_agent._client = NS(messages=NS(create=lambda **kw: next(script)))
    r = rag_agent.ask("Who leads Team Orion?")
    assert r["searches"] == ["Team Orion"] and "TEAM-001" in r["retrieved"]
    assert r["citations_ok"] == 1 and r["citations_bad"] == 0 and r["tool_errors"] == 0
