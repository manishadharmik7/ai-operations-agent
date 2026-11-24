from sqlalchemy.orm import Session
from database import engine , Employee , Ticket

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

   