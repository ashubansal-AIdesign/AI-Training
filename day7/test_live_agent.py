"""Optional, costs money: debug ONE golden case against the real agent.   pytest -m live -k Q7"""
import os

import pytest

import graders
import harness
import rag_agent

CASES = harness.load_cases()


@pytest.mark.live
@pytest.mark.skipif(not os.getenv("ANTHROPIC_API_KEY"), reason="needs ANTHROPIC_API_KEY")
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_case(case):
    g = graders.grade(case, rag_agent.ask(case["question"], user=None))
    assert g["passed"], f"{case['id']} failed checks: {g['failed_checks']} ({g['failure_category']})"
