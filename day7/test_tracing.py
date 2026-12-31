import os
import subprocess
import sys
from pathlib import Path

import pytest

import tracing

ROOT = Path(__file__).resolve().parent


def test_tracing_is_a_no_op_by_default():
    assert tracing.BACKEND == "none"
    f = tracing.span("x")(lambda: 41 + 1)
    assert f() == 42
    with tracing.attributes(case_id="Q1", category="single_hop"):
        tracing.score("pass", True)
    tracing.flush()


@pytest.mark.parametrize("backend,module", [("langfuse", "langfuse"), ("langsmith", "langsmith")])
def test_backend_loads_and_never_crashes_without_keys(backend, module):
    pytest.importorskip(module)
    code = ("import tracing\n"
            "@tracing.span('demo')\n"
            "def f(x):\n    return x + 1\n"
            "with tracing.attributes(case_id='Q1', category='c'):\n    assert f(1) == 2\n    tracing.score('pass', True)\n"
            "tracing.flush(); print('ok')")
    env = {**os.environ, "TRACING": backend}
    for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGSMITH_API_KEY", "LANGSMITH_TRACING"):
        env.pop(k, None)
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and "ok" in out.stdout, out.stderr[-500:]
