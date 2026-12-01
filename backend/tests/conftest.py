"""Permit calculator-only tests without needing running observability services.

In the real backend, the existing app.observability.tracing module is used.
"""
import sys
import types
from pathlib import Path
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import app.observability.tracing  # noqa: F401
except ModuleNotFoundError:
    pkg = types.ModuleType("app.observability")
    pkg.__path__ = []
    tracing = types.ModuleType("app.observability.tracing")

    class DummySpan:
        def set_attribute(self, *_args, **_kwargs):
            pass

    @contextmanager
    def span(_name, _attributes=None):
        yield DummySpan()

    tracing.span = span
    tracing.get_current_trace_id = lambda: None
    sys.modules["app.observability"] = pkg
    sys.modules["app.observability.tracing"] = tracing
