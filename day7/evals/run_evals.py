"""Run the eval suite against the live agent:
    python evals/run_evals.py                               run all 25 cases
    python evals/run_evals.py --judge                       also run the faithfulness judge
    python evals/run_evals.py --save-baseline               save this run as the baseline to compare against later
    python evals/run_evals.py --baseline evals/baseline.json --max-drop 0.05    the CI gate (exit code 1 on regression)"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT))

import harness, report, tracing  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", help="comma-separated case ids, e.g. Q1,Q7")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--baseline")
    ap.add_argument("--max-drop", type=float, default=0.05)
    ap.add_argument("--min-pass", type=float, default=0.0)
    ap.add_argument("--save-baseline", action="store_true")
    a = ap.parse_args()

    import rag_agent
    cases = harness.load_cases()
    if a.ids:
        cases = [c for c in cases if c["id"] in a.ids.split(",")]
    if a.limit:
        cases = cases[:a.limit]
    judge_fn = None
    if a.judge:
        import judge
        judge_fn = judge.judge_faithfulness
    print(f"Running {len(cases)} cases x {a.trials} trial(s) with {a.workers} workers on {rag_agent.MODEL} (tracing: {tracing.BACKEND})")
    run = harness.run_suite(cases, lambda q: rag_agent.ask(q, use_cache=True, user=None), a.trials, a.workers, judge_fn)
    tracing.flush()

    baseline = json.loads(Path(a.baseline).read_text()) if a.baseline and Path(a.baseline).exists() else None
    if a.baseline and not baseline:
        print(f"(no baseline at {a.baseline} yet: only the absolute checks are applied. Use --save-baseline to create one.)")
    gate = harness.compare(run["summary"], baseline, a.max_drop, a.min_pass)
    cal_file = ROOT / "calibration_result.json"
    calibration = json.loads(cal_file.read_text()) if cal_file.exists() else None
    md = report.build_report(run, {"model": rag_agent.MODEL}, gate, calibration)
    (ROOT / "eval_report.md").write_text(md, encoding="utf-8")
    (ROOT / "results.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    if a.save_baseline:
        s = run["summary"]
        (ROOT / "baseline.json").write_text(json.dumps({"pass_rate": s["pass_rate"], "case_pass": s["case_pass"],
                                                        "by_category": s["by_category"], "model": rag_agent.MODEL}, indent=2))
        print("Saved evals/baseline.json")

    s = run["summary"]
    print(f"\nPASS RATE {s['pass_rate']:.0%} (outcome {s['outcome_pass_rate']:.0%}, trajectory {s['trajectory_pass_rate']:.0%})")
    print("Failure categories:", s["failure_categories"] or "none")
    print(f"Report: evals/eval_report.md | gate: {'PASS' if gate['ok'] else 'FAIL'}")
    for p in gate["problems"] + gate["notes"]:
        print("  -", p)
    sys.exit(0 if gate["ok"] else 1)


if __name__ == "__main__":
    main()
