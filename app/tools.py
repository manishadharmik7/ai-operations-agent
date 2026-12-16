from sqlalchemy.orm import Session
from app.database import engine , Employee , Ticket
from typing import Literal
from pydantic import BaseModel , ValidationError
from sqlalchemy import select


from app.rag.vector_store import search_runbooks as vector_search   # rename to avoid a name clash

class TicketCreate(BaseModel):
    employee_id: str
    description: str
    category: Literal["IT", "HR", "Finance"]
    priority: Literal["high", "medium","low","critical"]

def create_ticket(employee_id: str, description: str, 
                    category: Literal["IT", "HR", "Finance"],
                    priority: Literal["low", "medium", "high", "critical"],
                    new_problem: bool = False) -> dict:

    """
    Create a new support ticket when an employee reports a problem that IT, HR or Finance must act on. Requires a real employee ID.

    Args:
        employee_id: The employee ID, for example E101. Never invent it.
        description: Short summary of the problem in the employee's words, e.g. 'Laptop screen is broken'
        category: The category of the ticket, e.g. 'IT', 'HR', 'Finance'
        priority: critical = many people or a production system blocked; high = one person can't work; medium = work is slowed; low = a question or small request.
        new_problem: Set to true only after you checked the open tickets and the user's problem is different from all of them.
    """
    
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

        # 2b. Is there already an OPEN ticket for this employee in this category?
        open_tickets = find_open_tickets(data.employee_id, data.category)
        
        if open_tickets and not new_problem:
            return {
                "possible_duplicate": True,
                "open_tickets": open_tickets,
                "message": "No ticket was created. Compare the user's problem with these open tickets. "
                           "If it is the same problem, give the user the existing ticket id. "
                           "If it is different, call create_ticket again with new_problem=true.",
            }

        # 3. Save the ticket
        ticket = Ticket(employee_id=data.employee_id,description=data.description,
                        category=data.category, priority=data.priority)

        session.add(ticket)
        session.commit()  # (3) save it!
        return {"ticket_id": ticket.id, "status":ticket.status, "message": "ticket created"}

def get_leave_balance(employee_id: str) -> dict:
    """Get the remaining annual and sick leave days for an employee.

    Args:
        employee_id: The employee ID, for example E101.
    """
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
    """Get the status of a ticket.
    
    Args:
        ticket_id: The ticket ID number, for example 2.
    """

    with Session(engine) as session:
        ticket = session.get(Ticket,ticket_id)
        if ticket is None:
            return {"error" : f"ticket with id {ticket_id} not found"}
        return {
            "ticket_id":ticket.id,
            "employee_id": ticket.employee_id,      
            "description":ticket.description,
            "category":ticket.category,
            "status":ticket.status,
            "priority":ticket.priority
        }

MIN_SCORE = 0.3

def search_runbooks(query: str) -> dict:
    """
    Search the company's IT, HR and Finance runbooks and policies (how-to steps, rules, limits, contact numbers). Use this for any 'how do I…' or policy question. Never answer policy questions from memory.

    Args:
        query: A short search phrase, for example 'VPN keeps disconnecting'
    """
    hits = vector_search(query, k=3)
    hits = [h for h in hits if h['score'] >= MIN_SCORE]
    if len(hits) == 0:
        return {"results": [], "message": f"No relevant runbook found."}
    return {"results": hits}

def find_open_tickets(employee_id: str , category: str) -> list[dict]:
    """Return the employee's OPEN tickets in this category (read-only)."""
    with Session(engine) as session:
        query = select(Ticket).where(
                    Ticket.employee_id == employee_id,
                    Ticket.category == category,
                    Ticket.status == 'open'
                )  
        tickets = session.scalars(query).all()
        return [{"id": t.id, "description": t.description} for t in tickets]


# Tool name (as the LLM writes it) → the Python function to run (moved from step3b_tools_api.py)
TOOL_FUNCTIONS = {
    "get_leave_balance": get_leave_balance,
    "get_ticket_status": get_ticket_status,
    "create_ticket": create_ticket,
    "search_runbooks": search_runbooks,
}
