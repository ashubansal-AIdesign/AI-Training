"""Runs the golden cases through an agent function, grades them and summarises the results.
agent_fn(question) -> dict like rag_agent.ask returns. Tests pass fake agents; the CLI passes the real one."""
import json
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import graders
import tracing

ROOT = Path(__file__).resolve().parent
GOLDEN = ROOT / "golden.json"


def load_cases(path=GOLDEN):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@tracing.span("eval_case")
def _grade_in_trace(case, agent_fn, judge_fn):
    t0 = time.time()
    try:
        run = agent_fn(case["question"])
    except Exception as e:                                   # a crash is a failed case, not a crashed suite
        run = {"error": f"{type(e).__name__}: {e}"}
    g = graders.grade(case, run)
    verdict = None
    if judge_fn and case.get("expected") and run.get("retrieved") and not run.get("error"):
        verdict = judge_fn(case["question"], run.get("answer", ""), run["retrieved"])
    tracing.score("pass", g["passed"], comment=",".join(g["failed_checks"]))
    tracing.score("outcome", g["outcome_pass"])
    tracing.score("trajectory", g["trajectory_pass"])
    usage = run.get("usage", {})
    return {"case_id": case["id"], "category": case["category"], "question": case["question"], "answer": run.get("answer", ""),
            **{k: g[k] for k in ("passed", "outcome_pass", "trajectory_pass", "failed_checks", "failure_category")},
            "steps": run.get("steps", 0), "seconds": round(run.get("seconds", time.time() - t0), 2),
            "n_searches": len(run.get("searches", [])), "searches": run.get("searches", []),
            "retrieved": run.get("retrieved", []), "error": run.get("error"), "judge": verdict,
            "tokens_in": sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
            "tokens_out": usage.get("output_tokens", 0), "cache_read": usage.get("cache_read_input_tokens", 0)}


def run_case(case, agent_fn, judge_fn=None, trial=1):
    with tracing.attributes(case_id=case["id"], category=case["category"], trial=trial):
        r = _grade_in_trace(case, agent_fn, judge_fn)
    r["trial"] = trial
    return r


def run_suite(cases, agent_fn, trials=1, workers=4, judge_fn=None):
    jobs = [(c, t) for c in cases for t in range(1, trials + 1)]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(lambda j: run_case(j[0], agent_fn, judge_fn, j[1]), jobs))
    return {"results": results, "summary": summarise(results)}


def _rate(n, d):
    return round(n / d, 4) if d else 0.0


def summarise(results):
    n = len(results)
    by_cat = defaultdict(lambda: [0, 0])
    for r in results:
        by_cat[r["category"]][0] += r["passed"]
        by_cat[r["category"]][1] += 1
    per_case = defaultdict(list)
    for r in results:
        per_case[r["case_id"]].append(r["passed"])
    judged = [r["judge"]["verdict"] for r in results if r.get("judge")]
    return {
        "cases": len(per_case), "runs": n,
        "pass_rate": _rate(sum(r["passed"] for r in results), n),
        "outcome_pass_rate": _rate(sum(r["outcome_pass"] for r in results), n),
        "trajectory_pass_rate": _rate(sum(r["trajectory_pass"] for r in results), n),
        "by_category": {c: {"passed": p, "total": t, "rate": _rate(p, t)} for c, (p, t) in sorted(by_cat.items())},
        "failure_categories": dict(Counter(r["failure_category"] for r in results if r["failure_category"]).most_common()),
        "flaky_cases": sorted(c for c, v in per_case.items() if 0 < sum(v) < len(v)),
        "case_pass": {c: all(v) for c, v in per_case.items()},
        "critical_failures": sorted({r["case_id"] for r in results if r["category"] == "adversarial" and not r["passed"]}),
        "avg_steps": round(sum(r["steps"] for r in results) / n, 2) if n else 0,
        "avg_seconds": round(sum(r["seconds"] for r in results) / n, 2) if n else 0,
        "tokens_in": sum(r["tokens_in"] for r in results), "tokens_out": sum(r["tokens_out"] for r in results),
        "cache_read_tokens": sum(r["cache_read"] for r in results),
        "faithfulness": {"pass": judged.count("pass"), "fail": judged.count("fail"), "unknown": judged.count("unknown")} if judged else None,
    }


def compare(summary, baseline, max_drop=0.05, min_pass=0.0):
    """The regression gate. Fails on: pass rate drop beyond max_drop, any critical (adversarial) failure, or a pass rate under min_pass."""
    problems, notes = [], []
    if summary["critical_failures"]:
        problems.append(f"critical (adversarial) cases failed: {', '.join(summary['critical_failures'])}")
    if summary["pass_rate"] < min_pass:
        problems.append(f"pass rate {summary['pass_rate']:.0%} is below the minimum {min_pass:.0%}")
    if baseline:
        drop = baseline["pass_rate"] - summary["pass_rate"]
        if drop > max_drop:
            problems.append(f"pass rate fell {drop:.0%} (baseline {baseline['pass_rate']:.0%}, now {summary['pass_rate']:.0%}); allowed drop is {max_drop:.0%}")
        newly = sorted(c for c, ok in baseline.get("case_pass", {}).items() if ok and not summary["case_pass"].get(c, True))
        fixed = sorted(c for c, ok in baseline.get("case_pass", {}).items() if not ok and summary["case_pass"].get(c, False))
        if newly:
            notes.append(f"newly failing: {', '.join(newly)}")
        if fixed:
            notes.append(f"newly passing: {', '.join(fixed)}")
    return {"ok": not problems, "problems": problems, "notes": notes}
