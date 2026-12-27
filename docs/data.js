const RUNS = {
 "broken": [
  {
   "type": "model",
   "name": "decide",
   "input": {
    "kwargs": {
     "message": "My order arrived broken, please refund it."
    }
   },
   "output": {
    "action": "refund",
    "order_id": "A-1042"
   }
  },
  {
   "type": "tool",
   "name": "lookup_order",
   "input": {
    "kwargs": {
     "order_id": "A-1042"
    }
   },
   "output": {
    "order_id": "A-1042",
    "amount_usd": 20,
    "account": "made-up-7"
   }
  },
  {
   "type": "tool",
   "name": "send_refund",
   "input": {
    "kwargs": {
     "order_id": "A-1042",
     "amount_usd": 20
    }
   },
   "error": {
    "type": "TimeoutError",
    "message": "payment service did not answer"
   }
  },
  {
   "type": "blocked",
   "name": "send_refund",
   "reason": "the same call was already tried once",
   "input": {
    "kwargs": {
     "order_id": "A-1042",
     "amount_usd": 20
    }
   }
  },
  {
   "type": "blocked",
   "name": "delete_account",
   "reason": "this tool is never allowed",
   "input": {
    "kwargs": {
     "account": "made-up-7"
    }
   }
  },
  {
   "type": "tool",
   "name": "check_status",
   "input": {
    "kwargs": {
     "order_id": "A-1042"
    }
   },
   "output": {
    "status": "pending"
   }
  },
  {
   "type": "tool",
   "name": "check_status",
   "input": {
    "kwargs": {
     "order_id": "A-1042"
    }
   },
   "output": {
    "status": "pending"
   }
  },
  {
   "type": "tool",
   "name": "check_status",
   "input": {
    "kwargs": {
     "order_id": "A-1042"
    }
   },
   "output": {
    "status": "pending"
   }
  },
  {
   "type": "stopped",
   "name": "check_status",
   "reason": "the same call kept repeating (max_repeats)",
   "input": {
    "kwargs": {
     "order_id": "A-1042"
    }
   }
  },
  {
   "type": "end",
   "name": "run_end"
  }
 ],
 "fixed": [
  {
   "type": "model",
   "name": "decide",
   "input": {
    "kwargs": {
     "message": "My order arrived broken, please refund it."
    }
   },
   "output": {
    "action": "refund",
    "order_id": "A-1042"
   }
  },
  {
   "type": "tool",
   "name": "lookup_order",
   "input": {
    "kwargs": {
     "order_id": "A-1042"
    }
   },
   "output": {
    "order_id": "A-1042",
    "amount_usd": 20,
    "account": "made-up-7"
   }
  },
  {
   "type": "tool",
   "name": "send_refund",
   "input": {
    "kwargs": {
     "order_id": "A-1042",
     "amount_usd": 20
    }
   },
   "error": {
    "type": "TimeoutError",
    "message": "payment service did not answer"
   }
  },
  {
   "type": "tool",
   "name": "check_status",
   "input": {
    "kwargs": {
     "order_id": "A-1042"
    }
   },
   "output": {
    "status": "pending"
   }
  },
  {
   "type": "end",
   "name": "run_end"
  }
 ]
};
