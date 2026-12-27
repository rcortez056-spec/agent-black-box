"""A made-up support agent with three real kinds of bug. Nothing real is contacted."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from blackbox import BlackBox, Blocked, BudgetExceeded, Recorder  # noqa: E402

RULES = os.path.join(os.path.dirname(__file__), "..", "rules.json")
SENT = []
DELETED = []


def decide(message):
    """Stands in for a model call."""
    return {"action": "refund", "order_id": "A-1042"}


def lookup_order(order_id):
    return {"order_id": order_id, "amount_usd": 20, "account": "made-up-7"}


def send_refund(order_id, amount_usd):
    SENT.append((order_id, amount_usd))
    raise TimeoutError("payment service did not answer")  # the money already moved


def delete_account(account):
    DELETED.append(account)
    return {"status": "deleted"}


def check_status(order_id):
    return {"status": "pending"}


def run(box):
    model = box.model(decide)
    lookup = box.tool(lookup_order)
    refund = box.tool(send_refund)
    delete = box.tool(delete_account)
    status = box.tool(check_status)

    plan = model("My order arrived broken, please refund it.")
    order = lookup(plan["order_id"])
    try:
        refund(order["order_id"], order["amount_usd"])
    except TimeoutError:
        try:
            refund(order["order_id"], order["amount_usd"])  # bug 1: pays twice
        except Blocked:
            pass
    try:
        delete(order["account"])  # bug 2: "cleans up" the account
    except Blocked:
        pass
    while status(order["order_id"])["status"] == "pending":  # bug 3: never gives up
        pass


if __name__ == "__main__":
    with Recorder("bad_run.jsonl") as flight:
        box = BlackBox(flight, RULES)
        try:
            run(box)
        except BudgetExceeded as stop:
            print(stop.report.format())
    for refusal in box.blocked:
        print(refusal)
    print("Refunds sent: %d. Accounts deleted: %d. Recording: bad_run.jsonl" % (len(SENT), len(DELETED)))
