"""The multi-agent graph: plan -> parallel searchers -> analyse -> (loop back to plan, or write)."""
import operator
import os
import re
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

import agents
from budget import Budget, BudgetExceeded

MAX_ROUNDS = int(os.getenv("MAX_ROUNDS", 2))   # research rounds, including the first
SIMILARITY = 0.8        # word overlap above which two sub-questions count as the same search


def _words(s):
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def similar(a, b):
    wa, wb = _words(a), _words(b)
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= SIMILARITY


def is_new(q, seen):
    return not any(similar(q, s) for s in seen)


def _union(a, b):
    return list(a or []) + [x for x in (b or []) if x not in (a or [])]


class State(TypedDict, total=False):
    question: str
    subquestions: list                                  # what this round dispatches (replaced each round)
    seen: Annotated[list, _union]                       # every sub-question ever dispatched (loop detection)
    findings: Annotated[list, operator.add]             # searcher output, appended from parallel branches
    notes: Annotated[list, operator.add]                # warnings from parallel branches
    analysis: dict
    prev_gaps: list
    round: int
    halted: str                                         # why research stopped early, if it did
    result: dict


def build_graph(budget: Budget, max_rounds=MAX_ROUNDS):
    def plan(state):
        rnd = state.get("round", 0)
        try:
            gaps = state.get("analysis", {}).get("gaps") if rnd else None
            proposed = agents.plan(budget, state["question"], gaps, state.get("seen")).get("subquestions", [])
        except BudgetExceeded as e:
            return {"subquestions": [], "halted": f"budget: {e}"}
        fresh = []
        for q in proposed:
            if is_new(q, state.get("seen", []) + fresh):  # loop detection 1: never repeat a sub-question
                fresh.append(q)
        if not fresh:
            return {"subquestions": [], "halted": "loop detected: planner proposed only repeated sub-questions"}
        room = budget.affordable_searches()          # budget control: size the parallel fan-out to what is left
        if room == 0:
            return {"subquestions": [], "halted": "budget: not enough left for another search"}
        notes = [f"only {room} of {len(fresh)} sub-questions were run (budget)"] if len(fresh) > room else []
        fresh = fresh[:room]
        return {"subquestions": fresh, "seen": fresh, "notes": notes}

    def dispatch(state):
        if not state.get("subquestions"):
            return "write"
        return [Send("search", {"subquestion": q}) for q in state["subquestions"]]  # parallel fan-out

    def search(payload):
        try:
            return {"findings": [agents.search(budget, payload["subquestion"])]}
        except BudgetExceeded as e:
            return {"notes": [f"search skipped ({e})"]}

    def analyse(state):
        rnd = state.get("round", 0) + 1
        try:
            analysis = agents.analyse(budget, state.get("findings", []))
        except BudgetExceeded as e:
            return {"round": rnd, "halted": f"budget: {e}"}
        gaps = analysis.get("gaps", [])
        out = {"analysis": analysis, "round": rnd, "prev_gaps": gaps}
        if gaps and sorted(map(str.lower, gaps)) == sorted(map(str.lower, state.get("prev_gaps", []))):
            out["halted"] = "loop detected: the analyst reported the same gaps twice"   # loop detection 2
        elif gaps and budget.research_exhausted():
            out["halted"] = "budget: research allowance used up"
        return out

    def after_analyse(state):
        if state.get("halted") or not state.get("analysis", {}).get("gaps"):
            return "write"
        return "write" if state["round"] >= max_rounds else "plan"                      # loop detection 3: round cap

    def write(state):
        note = state.get("halted", "")
        if state.get("round", 0) >= max_rounds and state.get("analysis", {}).get("gaps"):
            note = note or f"stopped after {max_rounds} research rounds; gaps remain"
        if state.get("notes"):
            note = (note + "; " if note else "") + "; ".join(state["notes"])
        try:
            out = agents.write(budget, state["question"], state.get("analysis", {}), state.get("findings", []), note)
        except BudgetExceeded as e:   # even the reserve is gone: still hand back the research, without a model call
            note = (note + "; " if note else "") + f"writer skipped ({e})"
            out = agents.plain_report(state["question"], state.get("analysis", {}), state.get("findings", []), note)
        return {"result": {**out, "stopped_early": note}}

    g = StateGraph(State)
    for name, fn in (("plan", plan), ("search", search), ("analyse", analyse), ("write", write)):
        g.add_node(name, fn)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", dispatch, ["search", "write"])
    g.add_edge("search", "analyse")
    g.add_conditional_edges("analyse", after_analyse, ["plan", "write"])
    g.add_edge("write", END)
    return g.compile()


def research(question, budget=None, max_rounds=MAX_ROUNDS):
    budget = budget or Budget()
    graph = build_graph(budget, max_rounds)
    state = graph.invoke({"question": question, "round": 0, "seen": [], "findings": [], "notes": []},
                         {"recursion_limit": 25})  # loop detection 4: hard step cap enforced by LangGraph
    return {"question": question, "state": state, "result": state["result"], "budget": budget}
