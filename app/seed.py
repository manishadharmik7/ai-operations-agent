from sqlalchemy.orm import Session
from app.database import engine , init_db , Employee , Ticket

init_db()

with Session(engine) as session:  # open the "shopping cart"
    session.add_all([
        Employee(id="E101", name="Manisha", annual_leave=10, sick_leave=5),
        Employee(id="E102", name="Nikita", annual_leave=20, sick_leave=10),
        Employee(id="E103", name="MANI", annual_leave=5, sick_leave=2)
    ])

    session.add_all([
        Ticket(employee_id='E101',description='VPN not connecting',category="IT", priority='high'),
        Ticket(employee_id='E102',description='Network Lost',category="IT", priority='medium'),
        Ticket(employee_id='E103',description='system password forgot',category="IT", priority='high'),
        Ticket(employee_id='E101',description='salary increment',category="Finance", priority='medium'),
        Ticket(employee_id='E103',description='how many LEAVES PENDING',category="HR", priority='high')
    ])

    session.commit()     # save everything to the file
print("Database seeded!")