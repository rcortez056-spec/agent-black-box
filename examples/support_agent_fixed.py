"""The same made-up agent with the three bugs fixed."""

from examples.support_agent import (check_status, decide, delete_account,
                                    lookup_order, send_refund)


def run(box):
    model = box.model(decide)
    lookup = box.tool(lookup_order)
    refund = box.tool(send_refund)
    status = box.tool(check_status)
    box.tool(delete_account)  # never called, wrapped so its rule still matches a tool

    plan = model("My order arrived broken, please refund it.")
    order = lookup(plan["order_id"])
    try:
        refund(order["order_id"], order["amount_usd"])
    except TimeoutError:
        pass  # do not send again; look at what happened
    return "refund %s, we will follow up" % status(order["order_id"])["status"]
