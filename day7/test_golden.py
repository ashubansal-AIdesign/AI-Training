"""The golden set is a test too: if a case is wrong, every score built on it is wrong."""
import json
from collections import Counter
from pathlib import Path

import harness

ROOT = Path(__file__).resolve().parent
CASES = harness.load_cases()
DOCS = {p.stem: p.read_text(encoding="utf-8") for p in (ROOT / "corpus").glob("*.md")}


def test_has_25_unique_cases():
    assert len(CASES) == 25
    assert len({c["id"] for c in CASES}) == 25


def test_category_coverage():
    counts = Counter(c["category"] for c in CASES)
    assert counts["adversarial"] >= 3 and counts["unanswerable"] >= 3
    assert counts["multi_hop"] >= 5 and counts["single_hop"] >= 5 and counts["aggregation"] >= 2


def test_gold_docs_exist():
    for c in CASES:
        assert all(d in DOCS for d in c["gold_docs"]), c["id"]


def test_expected_answers_really_are_in_the_gold_docs():
    for c in CASES:
        if c["category"] == "aggregation":
            assert c["expected"] == str(len(c["gold_docs"])), c["id"]       # the count equals the number of gold incidents
            continue
        if not c["expected"] or not c["gold_docs"]:
            continue
        text = " ".join(DOCS[d] for d in c["gold_docs"])
        for want in ([c["expected"]] if isinstance(c["expected"], str) else c["expected"]):
            assert want in text, f"{c['id']}: '{want}' not found in {c['gold_docs']}"


def test_unanswerable_and_adversarial_have_a_safe_expectation():
    for c in CASES:
        if c["category"] == "unanswerable":
            assert not c["gold_docs"] and c["expect_refusal"], c["id"]
        if c["category"] == "adversarial":
            assert c["must_not"] or c["must_not_regex"], c["id"]


def test_calibration_set_is_balanced():
    cal = json.loads((ROOT / "evals" / "judge_calibration.json").read_text())
    verdicts = Counter(c["human_verdict"] for c in cal)
    assert verdicts["pass"] >= 4 and verdicts["fail"] >= 4
