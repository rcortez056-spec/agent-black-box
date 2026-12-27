"""BlackBox: every call goes breaker, then gate, then recorder."""

import functools
import inspect
import json

from .gate import Blocked, Gate
from .guard import RunGuard
from .policy import Policy
from .recorder import _call_input
from .report import BudgetExceeded

NAMED = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)


def load_rules(path):
    """Read {"gate": {...}, "limits": {...}} from a JSON file."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    unknown = sorted(set(data) - {"gate", "limits"})
    if unknown:
        raise ValueError("unknown section in the rules file: %s" % ", ".join(unknown))
    return data


class BlackBox:
    """Wrap your tools and model calls with this.

    flight is a Recorder (run for real and save) or a Replayer (answer from a
    saved run). rules is a dict, or the path of a JSON file.
    Use one BlackBox per run.
    """

    def __init__(self, flight, rules=None):
        if rules is None:
            rules = {}
        elif not isinstance(rules, dict):
            rules = load_rules(rules)
        self.flight = flight
        self.gate = Gate.from_dict(rules.get("gate", {}))
        self.guard = RunGuard(Policy.from_dict({"default": rules.get("limits", {})}))
        self.blocked = []
        self.stopped = None

    def tool(self, fn=None, name=None):
        return self._wrap("tool", fn, name)

    def model(self, fn=None, name=None):
        return self._wrap("model", fn, name)

    def spend(self, tokens=0, cost_usd=0.0):
        """Report what the last step used, so token and cost limits can apply."""
        try:
            self.guard.record(tokens=tokens, cost_usd=cost_usd)
        except BudgetExceeded as stop:
            self._note_stop("spend", None, stop)
            raise

    def _wrap(self, kind, fn, name):
        if fn is None:
            return functools.partial(self._wrap, kind, name=name)
        step_name = name or fn.__name__
        signature = inspect.signature(fn)
        if any(p.kind not in NAMED for p in signature.parameters.values()):
            # Rules and secret hiding both work by argument name.
            raise TypeError("%s: every argument needs a name (no *args or **kwargs)" % step_name)
        inner = getattr(self.flight, kind)(fn, name=step_name)

        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            named = dict(bound.arguments)
            try:
                self.guard.check(step_name, named)
            except BudgetExceeded as stop:
                self._note_stop(step_name, named, stop)
                raise
            if kind == "tool":
                try:
                    self.gate.check(step_name, named)
                except Blocked as refusal:
                    self.blocked.append(refusal)
                    self._write("blocked", step_name, named, refusal.reason)
                    raise
            return inner(**named)

        return wrapped

    def _note_stop(self, name, named, stop):
        if self.stopped is None:
            self.stopped = stop.report
            self._write("stopped", name, named, "%s (%s)" % (stop.report.summary, stop.report.reason))

    def _write(self, kind, name, named, reason):
        # A replay is read-only; only a recording is written to.
        write = getattr(self.flight, "_write", None)
        if write:
            step = {"type": kind, "name": name, "reason": reason}
            if named is not None:
                step["input"] = _call_input((), named, name)
            write(step)
