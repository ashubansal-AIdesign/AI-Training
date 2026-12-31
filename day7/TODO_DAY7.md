# Day 7 To-Do: Evaluation & Observability (4 hours)

**Goal:** prove your agent works, and catch regressions before a client does.
**Deliverable:** eval report (pass rate + failure categories) and a screenshot of your trace dashboard.
**Agent under test: your Day 4 RAG agent.** (Why: its questions have exact, checkable answers. Day 6's web research gives different results every run and has no ground truth to grade against.)

## Before you start (10 min)
- [ ] Day 6 work is pushed
- [ ] Ask Mayank which tracing tool your training project uses: **Langfuse or LangSmith**, and get the keys
- [ ] `ANTHROPIC_API_KEY` is set in your terminal

## 1. Theory (60 min)
- [ ] Read Anthropic: [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). Focus on: outcome vs transcript, the three grader types, capability vs regression evals.
- [ ] Read the talk summary and transcript [Building AI Agent Evals: Designing Graders That Measure Outcomes](https://answers.databricks.com/building-ai-agent-evals-designing-graders-that-measure-outcomes-gNsgMVIcwpw) (an Anthropic applied-AI talk). Jump to *Outcomes vs Agent Transcripts* (11:58) and *Calibration and Human Oversight* (15:49).
- [ ] Skim [Langfuse: observability and tracing](https://langfuse.com/observability) and the [Langfuse docs home](https://langfuse.com/docs). Know: trace, span/observation, generation, score.
- [ ] Skim the [GitHub Actions docs](https://docs.github.com/en/actions): workflow, job, step, secret, artifact.
- [ ] Be able to answer: What is the difference between an outcome check and a trajectory check? When is an LLM judge better than code, and why must you calibrate it? Why do evals belong in CI?

## 2. Demo (30 min)
- [ ] Watch [Langfuse walkthrough: agent tracing, evals, experiments](https://www.youtube.com/watch?v=THfB4p2xCFY) (demo by a Langfuse co-founder)
- [ ] Optional: [Langfuse complete tutorial 2026](https://www.youtube.com/watch?v=sEs4jf8cTvI)
- [ ] Using LangSmith instead? Use its docs at docs.langchain.com. The code supports it (`TRACING=langsmith`).

## 3. Lab (2 hours): see `LAB_STEPS.md`
- [ ] `python -m pytest -q` passes (about 30 tests, offline; a skipped tracing test is fine)
- [ ] First live run of all 25 cases, and you have read every failure
- [ ] Tracing on, and you have found one trace with its model calls, tool calls and scores
- [ ] Judge calibrated (agreement printed), then one `--judge` run
- [ ] One agent fix made, with a before and after pass rate
- [ ] Baseline saved, and you have seen the regression gate fail on purpose
- [ ] GitHub Actions workflow running (offline job green)

## 4. Review and submit (30 min)
- [ ] `evals/eval_report.md` has your 3 lines under "What I would fix first"
- [ ] Trace dashboard screenshot saved
- [ ] Commit `day7/` including `evals/baseline.json` and `evals/eval_report.md`; push
- [ ] Update Day 7 in the Progress Tracker

## Reminders
- [ ] Capstone (NL-to-SQL): the same pattern applies. Your capstone needs a golden set of 20+ cases with outcome AND trajectory checks, so note what you reused today.
- [ ] Day 8 is next: don't leave the adversarial cases at 3. Add one more you think of.
