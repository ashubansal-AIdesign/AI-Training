from types import SimpleNamespace as NS

import judge
import rag_agent


def fake_client(*responses):
    it = iter(responses)
    return NS(messages=NS(create=lambda **kw: next(it)))

def verdict(v, reason="r"):
    return NS(content=[NS(type="tool_use", name="submit_verdict", id="x", input={"verdict": v, "reason": reason})], stop_reason="tool_use")

def text(t):
    return NS(content=[NS(type="text", text=t)], stop_reason="end_turn")


def test_judge_returns_the_tool_verdict():
    rag_agent._client = fake_client(verdict("fail", "extra claim"))
    assert judge.judge_docs("q", "a", {"D-1": "doc"}) == {"verdict": "fail", "reason": "extra claim"}


def test_judge_retries_once_if_the_model_answers_in_text():
    rag_agent._client = fake_client(text("I think it passes."), verdict("pass"))
    assert judge.judge_docs("q", "a", {"D-1": "doc"})["verdict"] == "pass"


def test_judge_gives_up_as_unknown_not_as_pass():
    rag_agent._client = fake_client(text("hmm"), text("still hmm"))
    assert judge.judge_docs("q", "a", {"D-1": "doc"})["verdict"] == "unknown"
