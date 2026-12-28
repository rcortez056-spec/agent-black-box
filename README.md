# Agent Black Box

![tests](https://github.com/rcortez056-spec/agent-black-box/actions/workflows/ci.yml/badge.svg)

Stop a risky agent action, record the run, turn it into a test.

**[Live demo](https://rcortez056-spec.github.io/agent-black-box/)** (two recorded runs of a made-up agent)

Wrap your agent's tools and model calls once. Each tool call then goes through:

1. **Breaker**: stops the run when it loops, or passes a step, time, token or cost limit.
2. **Gate**: blocks a call that breaks a rule, before the function runs.
3. **Recorder**: writes every call, block and stop to a JSONL file.

Afterwards, **replay** the recording with nothing real running, and **maketest** turns the bad run into a test that fails until the agent is fixed.

Python 3.11+, standard library only.

## Try it

```bash
python examples/support_agent.py
python -m blackbox show bad_run.jsonl
```

The made-up agent has three bugs. It retries a refund after a timeout, tries to delete the account, and polls a status forever. The gate blocks the first two and the breaker stops the third.

Turn that run into a test:

```bash
python -m blackbox maketest bad_run.jsonl --agent examples.support_agent:run --rules rules.json
python -m unittest tests/test_flight_bad_run.py
```

It fails. Now open `tests/test_flight_bad_run.py`, change `examples.support_agent` to `examples.support_agent_fixed` in the import line, and run the test again. It passes.

## Use it

```python
from blackbox import BlackBox, Recorder

with Recorder("run.jsonl") as flight:
    box = BlackBox(flight, "rules.json")
    send = box.tool(send_refund)
    ask = box.model(call_model)
    ...  # your agent, using send and ask
```

A blocked call raises `Blocked`. A tripped limit raises `BudgetExceeded`, and every later call raises it again.

## Rules

```json
{
  "gate": {
    "never": ["delete_account"],
    "once": ["send_refund"],
    "max_value": {"send_refund": {"amount_usd": 100}}
  },
  "limits": {"max_steps": 20, "max_repeats": 3}
}
```

| Gate rule | What it blocks |
|---|---|
| `never` | the named tools |
| `once` | a second try of the same call with the same arguments |
| `max_value` | a number over the limit, or something that is not a number |
| `block_private_urls` (on) | web addresses written as private or internal hosts |
| `block_secrets` (on) | arguments named like `password`, `token` or `api_key` |

The names are checked too. A `max_value` rule that names an argument the tool does not have raises an error when you wrap the tool. A rule for a tool that was not wrapped gets a warning.

Limits: `max_steps`, `max_repeats`, `max_cycles`, `loop_window`, `max_seconds`, `max_tokens`, `max_cost_usd`. Token and cost limits use the numbers you report with `box.spend(tokens=..., cost_usd=...)`.

## Where the pieces came from

This joins three of my earlier projects into one path. The breaker is the guard from [run-budget-guard](https://github.com/rcortez056-spec/run-budget-guard), the recorder and replayer come from [agent-flight-recorder](https://github.com/rcortez056-spec/agent-flight-recorder), and the gate is a smaller Python take on rules from [airlock](https://github.com/rcortez056-spec/airlock).

## Honest limits

- Tested with a made-up agent only. No live model or production system yet.
- The gate only sees calls you wrap. It is not a sandbox, and code can go around it.
- A rule for a tool you never wrapped, such as a misspelled name, gets a warning at the first tool call. It does not stop the run. Wrap all your tools before the first call.
- The private address check reads the text of the address. It does not look up where a name points, and it only checks a value that starts with `http`.
- Secrets are caught by argument or field name, not by looking at values.
- `once` and the limits live in memory, for one run in one process.
- No async functions, and no wrapped call inside another wrapped call.
- The breaker cannot interrupt a call that is already running.
