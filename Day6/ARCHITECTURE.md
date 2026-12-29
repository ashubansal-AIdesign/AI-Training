# Architecture: multi-agent research assistant

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	plan(plan)
	search(search)
	analyse(analyse)
	write(write)
	__end__([<p>__end__</p>]):::last
	__start__ --> plan;
	analyse -.-> plan;
	analyse -.-> write;
	plan -.-> search;
	plan -.-> write;
	search --> analyse;
	write --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

## Roles
| Agent | Job | Tools |
|---|---|---|
| planner (orchestrator) | splits the question into 1-4 self-contained sub-questions; in later rounds writes follow-ups from the gaps | none (forced JSON output) |
| searcher (x1-4, in parallel) | answers one sub-question with at most 3 web searches; citations are checked against real results | web search |
| analyst | merges findings into claims with sources, flags conflicts and gaps | none (forced JSON output) |
| writer | writes the cited report from the claims | none |

## Controls
| Risk | Control | Where |
|---|---|---|
| Cost blow-up | shared token budget, call cap, and a reserve so the writer can always finish | `budget.py` |
| Repeated work | sub-questions are compared by word overlap and repeats are dropped | `graph.py` `is_new` |
| Endless loops | round cap, same-gaps detector, and LangGraph recursion limit | `graph.py` |
| Hallucinated sources | citations kept only if the URL was in the real search results | `agents.py` `search` |
| Conflicting outputs | analyst lists conflicts and the writer reports them under Limitations | `agents.py` |
