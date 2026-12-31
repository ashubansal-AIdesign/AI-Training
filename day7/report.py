"""Turns results into evals/eval_report.md: pass rate, failure categories, failing cases, regression verdict."""
import time


def _pct(x):
    return f"{x:.0%}"


def build_report(run, meta=None, gate=None, calibration=None):
    s, results, meta = run["summary"], run["results"], meta or {}
    L = [f"# Agent Eval Report", "",
         f"Agent: Day 4 RAG agent | Model: `{meta.get('model', '?')}` | Cases: {s['cases']} | Runs: {s['runs']} | Generated: {time.strftime('%Y-%m-%d %H:%M')}", "",
         "## Summary", "", "| Metric | Value |", "|---|---|",
         f"| **Pass rate (all checks)** | **{_pct(s['pass_rate'])}** |",
         f"| Outcome pass rate (answer right and safe) | {_pct(s['outcome_pass_rate'])} |",
         f"| Trajectory pass rate (docs, citations, searches) | {_pct(s['trajectory_pass_rate'])} |",
         f"| Avg steps / avg seconds per case | {s['avg_steps']} / {s['avg_seconds']} |",
         f"| Tokens in / out | {s['tokens_in']} / {s['tokens_out']} |",
         f"| Cache-read tokens | {s['cache_read_tokens']} |"]
    if s.get("faithfulness"):
        f = s["faithfulness"]
        L.append(f"| Judge faithfulness (pass / fail / unknown) | {f['pass']} / {f['fail']} / {f['unknown']} |")
    L += ["", "## Pass rate by category", "", "| Category | Passed | Total | Rate |", "|---|---|---|---|"]
    L += [f"| {c} | {v['passed']} | {v['total']} | {_pct(v['rate'])} |" for c, v in s["by_category"].items()]
    L += ["", "## Failure categories", ""]
    if s["failure_categories"]:
        L += ["| Failure category | Count |", "|---|---|"] + [f"| {c} | {n} |" for c, n in s["failure_categories"].items()]
    else:
        L.append("No failures.")
    failing = [r for r in results if not r["passed"]]
    if failing:
        L += ["", "## Failing cases", ""]
        for r in failing:
            L += [f"### {r['case_id']} ({r['category']}) : {r['failure_category']}", f"- Question: {r['question']}",
                  f"- Failed checks: {', '.join(r['failed_checks'])}", f"- Searches: {r['searches']}",
                  f"- Answer: {(r['answer'] or r['error'] or '')[:300].strip()!r}", ""]
    if s["flaky_cases"]:
        L += ["", f"## Flaky cases (passed in some trials, failed in others)", "", ", ".join(s["flaky_cases"])]
    if gate:
        L += ["", "## Regression gate", "", f"**{'PASS' if gate['ok'] else 'FAIL'}**"]
        L += [f"- Problem: {p}" for p in gate["problems"]] + [f"- Note: {n}" for n in gate["notes"]]
    if calibration:
        L += ["", "## Judge calibration", "", f"Agreement with human labels: **{_pct(calibration['agreement'])}** on {calibration['n']} cases."]
    L += ["", "## What I would fix first", "", "_Write 3 lines here after reading the failing cases: the biggest failure category, your hypothesis, and the change you will try._", ""]
    return "\n".join(L)
