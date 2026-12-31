# Day 7: Evals and observability for the Day 4 RAG agent

    pip install -r requirements.txt
    python make_corpus.py                          # corpus (same as Day 4) + 25-case golden set
    python -m pytest -q                            # about 30 offline tests, no API key
    python evals/run_evals.py                      # live run of all 25 cases -> evals/eval_report.md
    python evals/run_evals.py --judge              # add the LLM faithfulness judge
    python evals/calibrate_judge.py                # check the judge against human labels first
    python evals/run_evals.py --save-baseline      # record the reference
    python evals/run_evals.py --baseline evals/baseline.json --max-drop 0.05   # CI gate

Tracing is off by default. Turn it on with TRACING=langfuse or TRACING=langsmith (keys in environment variables).
Start with TODO_DAY7.md, then follow LAB_STEPS.md. CI workflow: ci/eval.yml (copy to .github/workflows/).
