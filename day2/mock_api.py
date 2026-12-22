"""Mock ticketing + CRM service. Run: uvicorn mock_api:app --port 8000"""
import asyncio
from typing import Literal
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Mock Ticketing + CRM")

CUSTOMERS = {
    "C-1": {"id": "C-1", "name": "Asha Verma", "company": "Northwind", "plan": "Enterprise"},
    "C-2": {"id": "C-2", "name": "Ravi Nair", "company": "Contoso", "plan": "Starter"},
}
TICKETS = {
    "T-101": {"id": "T-101", "customer_id": "C-1", "title": "Cannot log in", "status": "open",
              "priority": "high", "comments": []},
    "T-102": {"id": "T-102", "customer_id": "C-2", "title": "Invoice is wrong", "status": "in_progress",
              "priority": "medium", "comments": []},
    "T-103": {"id": "T-103", "customer_id": "C-1", "title": "Export is slow", "status": "resolved",
              "priority": "low", "comments": []},
}

chaos = {"mode": "off", "count": 0}  # off | slow | error500 | flaky


class ChaosIn(BaseModel):
    mode: Literal["off", "slow", "error500", "flaky"]


class StatusIn(BaseModel):
    status: Literal["open", "in_progress", "resolved", "closed"]


class CommentIn(BaseModel):
    comment: str


@app.post("/_chaos")
def set_chaos(body: ChaosIn):
    """Switch failure injection on or off."""
    chaos.update(mode=body.mode, count=0)
    return chaos


async def maybe_fail():
    mode = chaos["mode"]
    if mode == "slow":
        await asyncio.sleep(10)
    elif mode == "error500":
        raise HTTPException(500, "Injected server error")
    elif mode == "flaky":
        chaos["count"] += 1
        if chaos["count"] % 2 == 1:  # every odd call fails
            raise HTTPException(503, "Injected temporary failure")


@app.get("/tickets", dependencies=[Depends(maybe_fail)])
def list_tickets(status: str | None = None, customer_id: str | None = None,
                 priority: str | None = None):
    rows = [t for t in TICKETS.values()
            if (not status or t["status"] == status)
            and (not customer_id or t["customer_id"] == customer_id)
            and (not priority or t["priority"] == priority)]
    return rows


@app.get("/tickets/{ticket_id}", dependencies=[Depends(maybe_fail)])
def get_ticket(ticket_id: str):
    if ticket_id not in TICKETS:
        raise HTTPException(404, f"Ticket {ticket_id} does not exist. Use search_tickets to find valid IDs.")
    return TICKETS[ticket_id]


@app.patch("/tickets/{ticket_id}", dependencies=[Depends(maybe_fail)])
def update_status(ticket_id: str, body: StatusIn):
    if ticket_id not in TICKETS:
        raise HTTPException(404, f"Ticket {ticket_id} does not exist. Use search_tickets to find valid IDs.")
    TICKETS[ticket_id]["status"] = body.status
    return TICKETS[ticket_id]


@app.post("/tickets/{ticket_id}/comments", dependencies=[Depends(maybe_fail)])
def add_comment(ticket_id: str, body: CommentIn):
    if ticket_id not in TICKETS:
        raise HTTPException(404, f"Ticket {ticket_id} does not exist. Use search_tickets to find valid IDs.")
    TICKETS[ticket_id]["comments"].append(body.comment)
    return TICKETS[ticket_id]


@app.get("/customers/{customer_id}", dependencies=[Depends(maybe_fail)])
def get_customer(customer_id: str):
    if customer_id not in CUSTOMERS:
        raise HTTPException(404, f"Customer {customer_id} does not exist.")
    return CUSTOMERS[customer_id]
