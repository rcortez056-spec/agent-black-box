import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
import warnings

from blackbox import (BlackBox, Blocked, BudgetExceeded, Gate, Recorder, Replayer, load)
from blackbox.cli import main
from examples import support_agent, support_agent_fixed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.path = os.path.join(self.dir, "run.jsonl")
        support_agent.SENT.clear()
        support_agent.DELETED.clear()

    def record_bad_run(self):
        with Recorder(self.path) as flight:
            box = BlackBox(flight, support_agent.RULES)
            with self.assertRaises(BudgetExceeded):
                support_agent.run(box)
        return box


class GateTests(unittest.TestCase):
    def blocked(self, gate, tool, args):
        with self.assertRaises(Blocked):
            gate.check(tool, args)

    def test_never(self):
        self.blocked(Gate(never=["drop"]), "drop", {})
        Gate(never=["drop"]).check("read", {})

    def test_once_only_blocks_the_same_arguments(self):
        gate = Gate(once=["pay"])
        gate.check("pay", {"id": 1})
        gate.check("pay", {"id": 2})
        self.blocked(gate, "pay", {"id": 1})

    def test_max_value_edges_and_bad_values(self):
        gate = Gate(max_value={"pay": {"usd": 100}})
        gate.check("pay", {"usd": 100})
        for bad in (100.01, "5", float("nan"), None, True):
            self.blocked(gate, "pay", {"usd": bad})

    def test_private_addresses(self):
        gate = Gate()
        for url in ("http://localhost/x", "https://10.0.0.2", "http://169.254.169.254/",
                    "http://a@192.168.1.1", "https://db.internal/x"):
            self.blocked(gate, "get", {"url": url})
        gate.check("get", {"url": "https://example.com/10.0.0.1"})

    def test_secret_names_anywhere(self):
        gate = Gate()
        self.blocked(gate, "send", {"body": [{"apiKey": "x"}]})
        gate.check("send", {"token_count": 5})

    def test_mistyped_tool_name_warns(self):
        with tempfile.TemporaryDirectory() as folder:
            with Recorder(os.path.join(folder, "run.jsonl")) as flight:
                box = BlackBox(flight, {"gate": {"once": ["send_refnd"]}})
                send = box.tool(lambda order_id: order_id, name="send_refund")
                with self.assertWarnsRegex(UserWarning, "send_refnd"):
                    send("A-1")

    def test_right_names_do_not_warn(self):
        with tempfile.TemporaryDirectory() as folder:
            with Recorder(os.path.join(folder, "run.jsonl")) as flight:
                box = BlackBox(flight, {"gate": {"once": ["send_refund"]}})
                send = box.tool(lambda order_id: order_id, name="send_refund")
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    send("A-1")

    def test_mistyped_argument_name_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with Recorder(os.path.join(folder, "run.jsonl")) as flight:
                box = BlackBox(flight, {"gate": {"max_value": {"pay": {"amout": 5}}}})
                with self.assertRaisesRegex(ValueError, "amout"):
                    box.tool(lambda amount: amount, name="pay")

    def test_mistyped_rule_is_refused(self):
        with self.assertRaises(ValueError):
            Gate.from_dict({"nevr": ["drop"]})


class BoxTests(Case):
    def test_bad_run_is_contained_and_recorded(self):
        box = self.record_bad_run()
        self.assertEqual(len(support_agent.SENT), 1)
        self.assertEqual(support_agent.DELETED, [])
        self.assertEqual([b.tool for b in box.blocked], ["send_refund", "delete_account"])
        types = [s["type"] for s in load(self.path)]
        self.assertEqual(types, ["model", "tool", "tool", "blocked", "blocked",
                                 "tool", "tool", "tool", "stopped", "end"])

    def test_replay_runs_nothing_real(self):
        self.record_bad_run()
        support_agent.SENT.clear()
        flight = Replayer(self.path, strict=False)
        flight.check(lambda f: support_agent_fixed.run(BlackBox(f, support_agent.RULES)))
        self.assertEqual(support_agent.SENT, [])

    def test_positional_arguments_are_checked_and_hidden(self):
        def pay(usd, api_key="k"):
            return "ok"

        with Recorder(self.path) as flight:
            box = BlackBox(flight, {"gate": {"max_value": {"pay": {"usd": 10}}}})
            with self.assertRaises(Blocked):
                box.tool(pay)(11)
        with open(self.path, encoding="utf-8") as handle:
            self.assertNotIn('"k"', handle.read())

    def test_star_arguments_are_refused(self):
        with Recorder(self.path) as flight:
            with self.assertRaises(TypeError):
                BlackBox(flight).tool(lambda **kwargs: None, name="x")

    def test_cost_limit_is_recorded(self):
        with Recorder(self.path) as flight:
            box = BlackBox(flight, {"limits": {"max_cost_usd": 1}})
            with self.assertRaises(BudgetExceeded):
                box.spend(cost_usd=2)
        self.assertEqual(load(self.path)[0]["type"], "stopped")


class MakeTestTests(Case):
    def make(self, out):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(["maketest", self.path, "--agent", "examples.support_agent:run",
                         "--rules", os.path.join(ROOT, "rules.json"), "--out", out, "--root", ROOT])

    def run_test(self, out):
        env = dict(os.environ, PYTHONPATH=ROOT)
        return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", out],
                              capture_output=True, text=True, env=env)

    def test_fails_on_the_bug_and_passes_on_the_fix(self):
        self.record_bad_run()
        out = os.path.join(self.dir, "tests")
        self.assertEqual(self.make(out), 0)
        self.assertNotEqual(self.run_test(out).returncode, 0)
        test = os.path.join(out, "test_flight_run.py")
        with open(test, encoding="utf-8") as handle:
            text = handle.read().replace("examples.support_agent import", "examples.support_agent_fixed import")
        with open(test, "w", encoding="utf-8") as handle:
            handle.write(text)
        result = self.run_test(out)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clean_run_is_refused(self):
        with Recorder(self.path) as flight:
            support_agent_fixed.run(BlackBox(flight, support_agent.RULES))
        self.assertEqual(self.make(os.path.join(self.dir, "tests")), 2)


if __name__ == "__main__":
    unittest.main()
