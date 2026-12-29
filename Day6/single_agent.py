"""Baseline: ONE agent with web search, no orchestration. Use it to compare cost and quality with the multi-agent run."""
import sys

import llm
from budget import Budget

SYSTEM = ("You are a research assistant. Use web_search (at most 8 searches), then write a concise report with a "
          "summary, key findings and limitations. Cite sources as URLs in parentheses.")

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or input("Research question: ")
    budget = Budget()
    res = llm.call(budget, "single", SYSTEM, question, search_uses=8, max_tokens=2500)
    print(res.text, "\n")
    print(budget.table())
