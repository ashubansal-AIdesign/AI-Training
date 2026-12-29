# Day 6: Multi-agent research assistant

Planner + 3 parallel searchers + analyst + writer, built on LangGraph, with token budgets, loop detection and a cost report.

    pip install -r requirements.txt
    python test_day6.py                          # offline tests, no key
    python main.py "your research question"      # multi-agent run
    python single_agent.py "same question"       # one-agent baseline
    python make_diagram.py                       # writes ARCHITECTURE.md

Start with TODO_DAY6.md, then follow LAB_STEPS.md.
Settings (environment variables): BUDGET_TOKENS, WRITER_RESERVE, BUDGET_CALLS, MAX_ROUNDS, EST_SEARCH_TOKENS, CLAUDE_MODEL, PRICE_IN, PRICE_OUT, PRICE_SEARCH.
