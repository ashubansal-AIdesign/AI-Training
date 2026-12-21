"""Shared tools for both agents."""
import ast, operator
from datetime import datetime, timezone

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.USub: operator.neg}

def _eval(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.operand))
    raise ValueError("only numbers and + - * / are allowed")

def calculator(expression: str) -> str:
    return str(_eval(ast.parse(expression, mode="eval").body))

def current_time() -> str:
    return datetime.now(timezone.utc).isoformat()

def get_ticket_status(ticket_id: str) -> str:
    return {"T-101": "Open", "T-102": "Resolved"}[ticket_id]

FUNCS = {"calculator": calculator, "get_ticket_status": get_ticket_status, "current_time": current_time}

SPECS = [
    ("calculator", "Evaluate arithmetic using + - * / and brackets.",
     {"type": "object", "properties": {"expression": {"type": "string"}},
      "required": ["expression"]}),
    ("current_time", "Get the current date and time in UTC.",
     {"type": "object", "properties": {}}),
    ("get_ticket_status", "Get the status of a support ticket, e.g. T-101.",
     {"type": "object", "properties": {"ticket_id": {"type": "string"}},
      "required": ["ticket_id"]}),
]

def run_tool(name, args):
    """Return (output, is_error). Errors go back to the model so it can recover."""
    try:
        return FUNCS[name](**args), False
    except Exception as e:
        return f"{type(e).__name__}: {e}", True
