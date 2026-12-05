from sqlalchemy.orm import Session
from database import engine , Employee , Ticket
from typing import Literal
from pydantic import BaseModel , ValidationError

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent / "RAG"))  # let Python find RAG/ files
from vector_store import search_runbooks as vector_search   # rename to avoid a name clash

class TicketCreate(BaseModel):
    employee_id: str
    description: str
    category: Literal["IT", "HR", "Finance"]
    priority: Literal["high", "medium","low","critical"]

def create_ticket(employee_id: str, description: str, category: str, priority: str) -> dict:
    #1. Validate the LLM's arguments
    try:
        data= TicketCreate(employee_id=employee_id, description=description,
        category=category, priority=priority)
    except ValidationError as e:
        return {"error" : f"invalid ticket data: {e}"}

    with Session(engine) as session:
        # 2. Does the employee exist?
        if session.get(Employee,data.employee_id) is None:
            return {"error": f"employee {data.employee_id} not found"}

        # 3. Save the ticket
        ticket = Ticket(employee_id=data.employee_id,description=data.description,
                        category=data.category, priority=data.priority)

        session.add(ticket)
        session.commit()  # (3) save it!
        return {"ticket_id": ticket.id, "status":ticket.status, "message": "ticket created"}

def get_leave_balance(employee_id: str) -> dict:
    
    with Session(engine) as session:
        employee = session.get(Employee, employee_id)   # find a row by it's primary key
        if employee is None:
            return {"error": f"employee {employee_id} not found"}
        return {
            "employee_id": employee.id,
            "name": employee.name,
            "annual_leave": employee.annual_leave,
            "sick_leave": employee.sick_leave
        }
    
def get_ticket_status(ticket_id: int) -> dict:

    with Session(engine) as session:
        ticket = session.get(Ticket,ticket_id)
        if ticket is None:
            return {"error" : f"ticket with id {ticket_id} not found"}
        return {
            "ticket_id":ticket.id,
            "description":ticket.description,
            "category":ticket.category,
            "status":ticket.status,
            "priority":ticket.priority
        }

MIN_SCORE = 0.3

def search_runbooks(query: str) -> dict:
    hits = vector_search(query, k=3)
    hits = [h for h in hits if h['score'] >= MIN_SCORE]
    if len(hits) == 0:
        return {"results": [], "message": f"No relevant runbook found."}
    return {"results": hits}