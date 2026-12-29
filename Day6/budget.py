"""Token and search budget shared by every agent. Thread-safe, because subagents run in parallel."""
import os
import threading
from collections import defaultdict


class BudgetExceeded(Exception):
    """Raised before a call that would go over a limit."""


def _num(x):
    return x if isinstance(x, (int, float)) else 0


class Budget:
    def __init__(self, max_tokens=None, writer_reserve=None, max_calls=None):
        self.max_tokens = max_tokens or int(os.getenv("BUDGET_TOKENS", 150_000))
        self.writer_reserve = writer_reserve or int(os.getenv("WRITER_RESERVE", 20_000))  # kept back so the report can always be written
        self.max_calls = max_calls or int(os.getenv("BUDGET_CALLS", 30))
        self.est_search_tokens = int(os.getenv("EST_SEARCH_TOKENS", 15_000))  # rough cost of one searcher; used to size the fan-out
        self.lock = threading.Lock()
        self.calls = 0
        self.by_agent = defaultdict(lambda: {"calls": 0, "input": 0, "output": 0, "searches": 0})

    @property
    def total_tokens(self):
        return sum(a["input"] + a["output"] for a in self.by_agent.values())

    def research_exhausted(self):
        """True when only the writer's reserve is left."""
        return self.total_tokens >= self.max_tokens - self.writer_reserve

    def affordable_searches(self):
        """How many parallel searchers fit in what is left of the research allowance."""
        left = self.max_tokens - self.writer_reserve - self.total_tokens
        return max(0, left // self.est_search_tokens)

    def check(self, agent):
        """Call before every model call. Research agents stop at (max - reserve); the writer may use the reserve."""
        with self.lock:
            if agent != "writer" and self.calls >= self.max_calls:  # the writer is exempt so research is never lost
                raise BudgetExceeded(f"call limit reached ({self.max_calls})")
            limit = self.max_tokens if agent == "writer" else self.max_tokens - self.writer_reserve
            if self.total_tokens >= limit:
                raise BudgetExceeded(f"token budget reached for {agent} ({self.total_tokens}/{limit})")

    def record(self, agent, usage):
        with self.lock:
            a = self.by_agent[agent]
            a["calls"] += 1
            self.calls += 1
            a["input"] += sum(_num(getattr(usage, k, 0)) for k in
                              ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            a["output"] += _num(getattr(usage, "output_tokens", 0))
            tool = getattr(usage, "server_tool_use", None)
            a["searches"] += _num(getattr(tool, "web_search_requests", 0)) if tool else 0

    def report(self):
        """Per-agent usage and, if you set prices, an estimated dollar cost for the run."""
        with self.lock:
            rows = {k: dict(v) for k, v in self.by_agent.items()}
        total = {"calls": sum(r["calls"] for r in rows.values()), "input": sum(r["input"] for r in rows.values()),
                 "output": sum(r["output"] for r in rows.values()), "searches": sum(r["searches"] for r in rows.values())}
        p_in, p_out, p_search = (os.getenv(k) for k in ("PRICE_IN", "PRICE_OUT", "PRICE_SEARCH"))
        if p_in and p_out:  # $ per million tokens; PRICE_SEARCH is $ per 1000 searches. Copy them from the pricing page.
            total["usd"] = round((total["input"] * float(p_in) + total["output"] * float(p_out)) / 1e6
                                 + total["searches"] * float(p_search or 0) / 1000, 4)
        return {"agents": rows, "total": total, "budget_tokens": self.max_tokens}

    def table(self):
        r = self.report()
        lines = [f"{'agent':<11}{'calls':>6}{'input':>10}{'output':>9}{'searches':>10}"]
        for name, a in r["agents"].items():
            lines.append(f"{name:<11}{a['calls']:>6}{a['input']:>10}{a['output']:>9}{a['searches']:>10}")
        t = r["total"]
        lines.append(f"{'TOTAL':<11}{t['calls']:>6}{t['input']:>10}{t['output']:>9}{t['searches']:>10}")
        lines.append(f"tokens used: {t['input'] + t['output']} of {r['budget_tokens']} budget" +
                     (f" | estimated cost: ${t['usd']}" if "usd" in t else " | set PRICE_IN / PRICE_OUT / PRICE_SEARCH to see dollars"))
        return "\n".join(lines)
