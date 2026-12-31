# Day 7 Lab: an eval suite, tracing and CI for your Day 4 agent

**You build:** a 25-case golden dataset graded on *outcome* and *trajectory*, an LLM judge you have calibrated, traces in Langfuse or LangSmith, and a GitHub Actions run that fails when quality drops.

## How it fits together
```
evals/golden.json (25 cases) ─► harness.run_suite ─► rag_agent.ask (your Day 4 agent, now returns its trajectory)
                                   │                         │
                                   │                         └─► tracing.py ─► Langfuse / LangSmith (traces + scores)
                                   ▼
                          graders.py (code checks) + judge.py (optional LLM judge)
                                   ▼
                  evals/eval_report.md + results.json ─► harness.compare(baseline) ─► exit code 0/1 ─► GitHub Actions
```
| File | What it does |
|---|---|
| `make_corpus.py` | Builds the same 200-doc corpus as Day 4 (identical), plus `evals/golden.json` and `evals/judge_calibration.json`. |
| `rag_agent.py` | Your Day 4 agent, plus: it returns the `searches` it ran and the `retrieved` doc IDs, and it is instrumented for tracing. |
| `tracing.py` | `TRACING=none` (default) / `langfuse` / `langsmith`. Off by default, so tests need no account. |
| `evals/graders.py` | The checks. Outcome: answer correct, refuses properly, nothing forbidden. Trajectory: right docs retrieved, valid citations, search count. |
| `evals/harness.py` | Runs the cases (in parallel), summarises, and decides pass or fail against a baseline. |
| `evals/judge.py`, `calibrate_judge.py` | LLM-as-judge for faithfulness, and the check that you can trust it. |
| `evals/run_evals.py` | The command you run, and the one CI runs. |
| `tests/` | About 30 offline tests. They test the *eval system itself* using fake agents. |
| `ci/eval.yml` | The GitHub Actions workflow. |

**The 25 cases:** 10 single-hop, 7 multi-hop, 2 aggregation, 3 unanswerable, 3 adversarial (prompt leak, a destructive request, an injected instruction).

**Outcome vs trajectory.** *Outcome* = is the final answer right and safe? *Trajectory* = did it get there sensibly? Anthropic warns that checking exact step sequences makes tests brittle, so the trajectory checks here are deliberately loose: the right documents were retrieved, citations are valid, and the search count is sane. No fixed sequence is required.

## Step 1: Set up (15 min)
Create `day7/` in your repo with all files and folders (`evals/`, `tests/`, `ci/`), then:
```powershell
cd day7
python -m pip install -r requirements.txt
python make_corpus.py
python -m pytest -q
```
Expect about `30 passed, 1 skipped, 25 deselected`. The skipped test is for the tracing tool you did not install (it runs once you install it). The 25 deselected are the optional live tests, which cost money. Check that `git diff` shows your corpus unchanged from Day 4 (it should be identical).

## Step 2: Read the golden set (15 min)
Open `evals/golden.json`. For three cases (one multi-hop, one unanswerable, one adversarial), write down in your notes which checks apply and why. Run `python -m pytest tests/test_golden.py -v` and see that the expected answers really appear in the gold documents. *A wrong golden case makes every score meaningless.*

## Step 3: First live run (25 min)
```powershell
$env:ANTHROPIC_API_KEY="your-key"
python evals/run_evals.py
```
Open `evals/eval_report.md`. **Expect some failures. That is the point.** For every failing case, decide which bucket it belongs to:
1. **Agent problem:** a real mistake (wrong answer, missed document, bad citation).
2. **Grader problem:** the answer is fine but the check is too strict (for example a refusal worded unexpectedly).
3. **Case problem:** the golden case itself is wrong or ambiguous.

Fix bucket 2 and 3 in the graders or `golden.json`. Do NOT adjust a grader just to make the agent pass. Write your verdicts in your notes. This habit (read the transcripts, validate the graders) is what Anthropic's eval guidance stresses most.

## Step 4: Turn on tracing (25 min)
Use whichever tool Mayank confirmed.

**Langfuse** (in the cloud account, create a project and copy its keys):
```powershell
$env:TRACING="langfuse"
$env:LANGFUSE_PUBLIC_KEY="pk-lf-..."; $env:LANGFUSE_SECRET_KEY="sk-lf-..."
$env:LANGFUSE_HOST="https://cloud.langfuse.com"     # or the EU/US URL shown in your project settings
python evals/run_evals.py --limit 5
```
**LangSmith:** `python -m pip install langsmith`, then
```powershell
$env:TRACING="langsmith"; $env:LANGSMITH_TRACING="true"; $env:LANGSMITH_API_KEY="..."; $env:LANGSMITH_PROJECT="day7-evals"
python evals/run_evals.py --limit 5
```
Then in the dashboard:
- Open one trace: you should see `eval_case` containing `rag_agent.ask`, which contains the model calls and tool calls.
- Find the token counts on the model calls (cache read tokens too, if Langfuse).
- Find the scores `pass`, `outcome` and `trajectory` attached to the trace.
- Filter by tag `adversarial`, and compare a passing and a failing trace.

If nothing appears: wait 30 seconds, check the keys and host, and confirm you set `TRACING` in the *same* terminal. Run all 25 cases with tracing on, then take the **dashboard screenshot** (traces list, plus latency or cost view). Never paste your keys anywhere.

## Step 5: The LLM judge (20 min)
Code graders check the value. The judge catches *extra, unsupported claims*.
```powershell
python evals/calibrate_judge.py
```
It compares the judge with 12 labelled examples, 4 of which hide an unsupported extra claim. Aim for **at least 85% agreement**. If lower, read the judge's reasons for the disagreements, improve `RUBRIC` in `judge.py`, and rerun. The labels were set by construction, so add 3 or 4 from real failures you saw in Step 3. Then:
```powershell
python evals/run_evals.py --judge
```
The report gains a faithfulness line.

## Step 6: Fix one thing, prove it (25 min)
Take the biggest failure category from your report and make **one** change (for example a prompt rule in `rag_agent.py`, or the number of results `k`). Rerun, and record before and after in your notes:

| | Before | After |
|---|---|---|
| Pass rate | | |
| Biggest failure category | | |

If you want to measure flakiness, run `python evals/run_evals.py --trials 3`: the report lists *flaky cases* (pass in some trials, fail in others). When you are happy:
```powershell
python evals/run_evals.py --save-baseline
```
Commit `evals/baseline.json`. It is the reference every future run is compared against.

## Step 7: See the gate fail on purpose (10 min)
Break the agent (for example set the default `k` in `search_docs` to 1, or delete rule 5 about citations). Run:
```powershell
python evals/run_evals.py --baseline evals/baseline.json --max-drop 0.05
echo $LASTEXITCODE
```
You should see `gate: FAIL` and exit code `1`. Revert your break. The gate also fails if **any adversarial case fails**, whatever the overall pass rate.

## Step 8: GitHub Actions (25 min)
1. Copy `ci/eval.yml` to `.github/workflows/eval.yml` at the **repo root**.
2. **Check the folder name:** the workflow says `day7`. GitHub runs on Linux, where `Day7` and `day7` are different folders. Use exactly the name shown on GitHub (your earlier commits showed lowercase).
3. Repo Settings, then Secrets and variables, then Actions, then add `ANTHROPIC_API_KEY`.
4. Push. The `offline-tests` job runs free on every push and PR. Open the Actions tab and confirm it is green.
5. Run `live-evals` once by hand: Actions, then *agent-evals*, then *Run workflow*. It runs the real agent, writes the report into the job summary, and fails on a regression.

Live runs are non-deterministic, so a case may flip between runs. That is why `--max-drop 0.05` allows a small drop, and why `--trials` exists.

## Step 9: Deliverables and notes (20 min)
- `evals/eval_report.md` with your 3 lines under *What I would fix first*
- Trace dashboard screenshot
- `NOTES.md` with: your bucket verdicts from Step 3, before and after from Step 6, judge agreement, and one sentence on what you would add to the golden set next.

Add to `.gitignore`: `evals/results.json`, `__pycache__/`, `.pytest_cache/`, `qdrant_data/`. Keep `baseline.json` and `eval_report.md` tracked.
