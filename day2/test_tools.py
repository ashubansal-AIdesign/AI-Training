"""Tests the tools and error layer WITHOUT the model. Start the mock API first."""
import time, httpx
from tools import run_tool

def chaos(mode):
    httpx.post("http://127.0.0.1:8000/_chaos", json={"mode": mode})

def check(label, name, args, expect_error, contains=""):
    t = time.time()
    out, failed = run_tool(name, args)
    ok = failed == expect_error and contains in out
    print(f"{'PASS' if ok else 'FAIL'}  {label}  ({time.time() - t:.1f}s)\n      {out[:110]}")

chaos("off")
check("normal search", "search_tickets", {"status": "open"}, False, "T-101")
check("normal get", "get_ticket", {"ticket_id": "T-101"}, False, "Cannot log in")
check("unknown ticket", "get_ticket", {"ticket_id": "T-999"}, True, "does not exist")
check("malformed id", "get_ticket", {"ticket_id": "abc"}, True, "Expected the form")
check("bad status value", "update_ticket_status", {"ticket_id": "T-101", "status": "done"}, True, "Invalid arguments")
check("missing argument", "get_customer", {}, True, "Wrong arguments")
check("unknown tool", "delete_everything", {}, True, "Unknown tool")
check("priority filter", "search_tickets", {"priority": "high"}, False, '"total": 1')
for i in range(7):
    run_tool("add_ticket_comment", {"ticket_id": "T-103", "comment": f"note {i}"})
check("long comment list is trimmed", "get_ticket", {"ticket_id": "T-103"}, False, '"comments_total": 7')
out, _ = run_tool("get_ticket", {"ticket_id": "T-103"})
print("PASS" if "note 0" not in out and "note 6" in out else "FAIL", " only the latest 5 comments are shown")
chaos("flaky")
check("flaky service recovers via retry", "get_ticket", {"ticket_id": "T-102"}, False, "Invoice")
chaos("error500")
check("persistent 500 gives up cleanly", "get_ticket", {"ticket_id": "T-102"}, True, "unavailable")
chaos("slow")
check("timeout gives up cleanly", "get_ticket", {"ticket_id": "T-102"}, True, "timed out")
chaos("off")
