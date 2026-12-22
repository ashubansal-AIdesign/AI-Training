"""Five tools plus the error-handling layer."""
import json, os, re, time
import httpx

BASE = os.getenv("API_URL", "http://127.0.0.1:8000")
TIMEOUT, RETRIES, MAX_CHARS, MAX_COMMENTS = 3.0, 2, 4000, 5


class ToolError(Exception):
    """An error whose message is written for the model to read and act on."""


def call_api(method, path, **kwargs):
    """HTTP call with retries for transient failures only (timeouts, 5xx)."""
    problem = ""
    for attempt in range(RETRIES + 1):
        try:
            r = httpx.request(method, BASE + path, timeout=TIMEOUT, **kwargs)
        except httpx.TimeoutException:
            problem = "The service timed out."
        except httpx.ConnectError:
            raise ToolError("Cannot reach the service; it appears to be down. Do not retry; tell the user.")
        else:
            if r.is_success:
                return r.json()
            if r.status_code == 404:
                raise ToolError(r.json().get("detail", "Not found."))
            if r.status_code == 422:
                errs = "; ".join(f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}" for e in r.json()["detail"])
                raise ToolError(f"Invalid arguments: {errs}. Fix them and call again.")
            if r.status_code < 500:
                raise ToolError(f"Request rejected ({r.status_code}).")
            problem = f"The service returned error {r.status_code}."
        if attempt < RETRIES:
            time.sleep(0.5 * 2 ** attempt)  # 0.5s, then 1s
    raise ToolError(f"{problem} Retried {RETRIES} times. Tell the user the service is unavailable; do not keep retrying.")


def _check_id(value, prefix, label):
    if not isinstance(value, str) or not re.fullmatch(rf"{prefix}-\d+", value):
        raise ToolError(f"Invalid {label} '{value}'. Expected the form {prefix}-123.")


def search_tickets(status=None, customer_id=None, priority=None, limit=5):
    if customer_id:
        _check_id(customer_id, "C", "customer_id")
    params = {k: v for k, v in {"status": status, "customer_id": customer_id,
                                      "priority": priority}.items() if v}
    rows = call_api("GET", "/tickets", params=params)
    short = [{k: t[k] for k in ("id", "title", "status", "priority")} for t in rows[:limit]]
    return {"total": len(rows), "shown": len(short), "tickets": short}


def get_ticket(ticket_id):
    _check_id(ticket_id, "T", "ticket_id")
    ticket = call_api("GET", f"/tickets/{ticket_id}")
    comments = ticket.pop("comments")  # keep only the latest few to save tokens
    ticket["comments_total"] = len(comments)
    ticket["latest_comments"] = comments[-MAX_COMMENTS:]
    return ticket


def update_ticket_status(ticket_id, status):
    _check_id(ticket_id, "T", "ticket_id")
    return call_api("PATCH", f"/tickets/{ticket_id}", json={"status": status})


def add_ticket_comment(ticket_id, comment):
    _check_id(ticket_id, "T", "ticket_id")
    if not comment.strip():
        raise ToolError("Comment is empty.")
    return call_api("POST", f"/tickets/{ticket_id}/comments", json={"comment": comment})


def get_customer(customer_id):
    _check_id(customer_id, "C", "customer_id")
    return call_api("GET", f"/customers/{customer_id}")


FUNCS = {f.__name__: f for f in (search_tickets, get_ticket, update_ticket_status,
                                 add_ticket_comment, get_customer)}

def _spec(name, description, props, required):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": props, "required": required}}

STATUS = {"type": "string", "enum": ["open", "in_progress", "resolved", "closed"]}
TICKET_ID = {"type": "string", "description": "Ticket ID such as T-101."}
SPECS = [
    _spec("search_tickets",
          "Find support tickets, optionally filtered by status, priority or customer. Returns id, title, status and "
          "priority only; call get_ticket for full details. Use this first when you don't know a ticket ID.",
          {"status": STATUS, "customer_id": {"type": "string", "description": "Customer ID such as C-1."},
           "priority": {"type": "string", "enum": ["low", "medium", "high"]},
           "limit": {"type": "integer", "minimum": 1, "maximum": 20, "description": "Max tickets to return. Default 5."}}, []),
    _spec("get_ticket", "Get one ticket: customer_id, status, priority, comment count and the latest 5 comments.",
          {"ticket_id": TICKET_ID}, ["ticket_id"]),
    _spec("update_ticket_status", "Change a ticket's status. This modifies data.",
          {"ticket_id": TICKET_ID, "status": STATUS}, ["ticket_id", "status"]),
    _spec("add_ticket_comment", "Add a comment to a ticket. This modifies data.",
          {"ticket_id": TICKET_ID, "comment": {"type": "string"}}, ["ticket_id", "comment"]),
    _spec("get_customer", "Get a customer's name, company and plan. The customer_id comes from a ticket.",
          {"customer_id": {"type": "string", "description": "Customer ID such as C-1."}}, ["customer_id"]),
]


def run_tool(name, args):
    """Return (output_text, is_error). Never raises; the model gets every failure as text."""
    try:
        if name not in FUNCS:
            raise ToolError(f"Unknown tool '{name}'. Available: {', '.join(FUNCS)}.")
        out = json.dumps(FUNCS[name](**args))
        if len(out) > MAX_CHARS:
            out = out[:MAX_CHARS] + "... [truncated; narrow your query]"
        return out, False
    except ToolError as e:
        return str(e), True
    except TypeError as e:
        return f"Wrong arguments for {name}: {e}", True
    except Exception as e:  # last resort so the loop never crashes
        return f"Unexpected tool failure ({type(e).__name__}).", True
