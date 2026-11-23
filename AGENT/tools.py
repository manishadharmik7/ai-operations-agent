def get_leave_balance(employee_id):

    leave_balance = {
       "E101": {"Annual Leave": 10, "Sick Leave": 5},
       "E102": {"Annual Leave": 15, "Sick Leave": 3},
       "E103": {"Annual Leave": 8, "Sick Leave": 2},
    }
    if employee_id in leave_balance:
        return {"employee_id" : employee_id , "leaves" : leave_balance[employee_id]}
    return {"error" : f"employees with id {employee_id} not found"}

def get_ticket_status(ticket_id):

    ticket_status = {
        "TICKET001" : "Open",
        "TICKET002" : "In Progress",
        "TICKET003" : "Closed",
    }
    if ticket_id in ticket_status:
        return {"ticket_id" : ticket_id , "status" : ticket_status[ticket_id]}
    return {"error" : f"ticket with id {ticket_id} not found"}
