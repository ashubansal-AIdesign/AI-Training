"""Checks the judge against human labels before you trust it:  python evals/calibrate_judge.py
Rule of thumb: agreement under ~85% means fix the rubric first. A judge you have not calibrated is a guess."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT))

import judge, tracing  # noqa: E402

if __name__ == "__main__":
    cases = json.loads((ROOT / "judge_calibration.json").read_text(encoding="utf-8"))
    rows, agree = [], 0
    for c in cases:
        v = judge.judge_docs(c["question"], c["answer"], c["docs"])
        ok = v["verdict"] == c["human_verdict"]
        agree += ok
        rows.append({"id": c["id"], "human": c["human_verdict"], "judge": v["verdict"], "agree": ok, "note": c["note"], "judge_reason": v["reason"]})
        print(f"{'AGREE   ' if ok else 'DISAGREE'} {c['id']}: human={c['human_verdict']:<5} judge={v['verdict']:<7} ({c['note']})")
    out = {"agreement": round(agree / len(cases), 3), "n": len(cases), "rows": rows}
    (ROOT / "calibration_result.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nAgreement: {agree}/{len(cases)} = {out['agreement']:.0%}   (saved evals/calibration_result.json)")
    tracing.flush()
