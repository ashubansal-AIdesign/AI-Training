"""Tracing switch. TRACING=none (default) | langfuse | langsmith.
With none, every function here does nothing, so the agent and the tests run without any account."""
import contextlib
import os

BACKEND = os.getenv("TRACING", "none").strip().lower()


def _noop(name=None):
    return lambda fn: fn


if BACKEND == "langfuse":
    # Keys come from LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_HOST (or LANGFUSE_BASE_URL).
    from langfuse import get_client, observe, propagate_attributes

    def span(name):       return observe(name=name)
    def tool(name):       return observe(name=name, as_type="tool")
    def generation(name): return observe(name=name, as_type="generation")

    def record_usage(model, usage):
        g = lambda k: getattr(usage, k, 0) or 0
        get_client().update_current_generation(model=model, usage_details={
            "input": g("input_tokens"), "output": g("output_tokens"),
            "cache_read_input_tokens": g("cache_read_input_tokens"),
            "cache_creation_input_tokens": g("cache_creation_input_tokens")})

    def attributes(case_id="", category="", **meta):
        return propagate_attributes(trace_name=f"eval:{case_id}" if case_id else None, tags=["eval", category] if category else None,
                                    metadata={"case_id": str(case_id), **{k: str(v) for k, v in meta.items()}})

    def score(name, value, comment=""):
        get_client().score_current_trace(name=name, value=float(value), comment=comment or None)

    def flush():
        get_client().flush()

    def wrap_client(client):
        return client

elif BACKEND == "langsmith":
    # Keys come from LANGSMITH_API_KEY and LANGSMITH_TRACING=true (and LANGSMITH_PROJECT if you want a named project).
    from langsmith import Client, traceable, tracing_context
    from langsmith.run_helpers import get_current_run_tree
    from langsmith.wrappers import wrap_anthropic

    def span(name):       return traceable(name=name, run_type="chain")
    def tool(name):       return traceable(name=name, run_type="tool")
    def generation(name): return lambda fn: fn          # wrap_client() already traces every model call, with token usage
    def record_usage(model, usage): pass

    def attributes(case_id="", category="", **meta):
        return tracing_context(tags=["eval", category] if category else None, metadata={"case_id": str(case_id), **meta})

    def score(name, value, comment=""):
        run = get_current_run_tree()
        if run is not None:
            Client().create_feedback(run_id=run.id, key=name, score=float(value), comment=comment or None)

    def flush():
        Client().flush()

    def wrap_client(client):
        return wrap_anthropic(client)

else:
    span = tool = generation = _noop
    def record_usage(model, usage): pass
    def attributes(case_id="", category="", **meta): return contextlib.nullcontext()
    def score(name, value, comment=""): pass
    def flush(): pass
    def wrap_client(client): return client
