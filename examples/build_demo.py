"""Run both made-up agents for real and write their recordings into docs/data.js."""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from blackbox import BlackBox, BudgetExceeded, Recorder, load  # noqa: E402
from examples import support_agent, support_agent_fixed  # noqa: E402


def record(agent):
    path = os.path.join(tempfile.mkdtemp(), "run.jsonl")
    support_agent.SENT.clear()
    with Recorder(path) as flight:
        try:
            agent.run(BlackBox(flight, support_agent.RULES))
        except BudgetExceeded:
            pass
    return load(path)


if __name__ == "__main__":
    data = {"broken": record(support_agent), "fixed": record(support_agent_fixed)}
    target = os.path.join(os.path.dirname(__file__), "..", "docs", "data.js")
    with open(target, "w", encoding="utf-8") as handle:
        handle.write("const RUNS = %s;\n" % json.dumps(data, indent=1))
    print("wrote docs/data.js")
