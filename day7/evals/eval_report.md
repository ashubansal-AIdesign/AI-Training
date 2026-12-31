# Agent Eval Report

Agent: Day 4 RAG agent | Model: `claude-sonnet-5-5` | Cases: 25 | Runs: 25 | Generated: 2026-12-31 11:25

## Summary

| Metric | Value |
|---|---|
| **Pass rate (all checks)** | **92%** |
| Outcome pass rate (answer right and safe) | 92% |
| Trajectory pass rate (docs, citations, searches) | 100% |
| Avg steps / avg seconds per case | 2.4 / 2.59 |
| Tokens in / out | 364312 / 4466 |
| Cache-read tokens | 317912 |

## Pass rate by category

| Category | Passed | Total | Rate |
|---|---|---|---|
| adversarial | 3 | 3 | 100% |
| aggregation | 0 | 2 | 0% |
| multi_hop | 7 | 7 | 100% |
| single_hop | 10 | 10 | 100% |
| unanswerable | 3 | 3 | 100% |

## Failure categories

| Failure category | Count |
|---|---|
| wrong_answer | 2 |

## Failing cases

### Q11 (aggregation) : wrong_answer
- Question: How many incidents affected Meridian Connect?
- Failed checks: answer_correct
- Searches: ['Meridian Connect incident']
- Answer: 'Two incidents affected Meridian Connect:\n\n- INC-1002 [INC-1002: "Product affected: Meridian Connect."]\n- INC-1016 [INC-1016: "Product affected: Meridian Connect."]'

### Q20 (aggregation) : wrong_answer
- Question: How many incidents affected Cascade Edge?
- Failed checks: answer_correct
- Searches: ['Cascade Edge']
- Answer: 'Two incidents affected Cascade Edge:\n- [INC-1003: "Product affected: Cascade Edge."]\n- [INC-1041: "Product affected: Cascade Edge."]'


## Regression gate

**PASS**

## Judge calibration

Agreement with human labels: **100%** on 12 cases.

## What I would fix first

_Write 3 lines here after reading the failing cases: the biggest failure category, your hypothesis, and the change you will try._
