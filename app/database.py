from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase , Mapped , mapped_column

# Where the database file lives (created automatically)
engine = create_engine("sqlite:///helpdesk.db")

class Base(DeclarativeBase):
    pass

class Employee(Base):
    __tablename__ = "employees"
    id: Mapped[str] = mapped_column(primary_key=True) # "E101"
    name: Mapped[str]
    annual_leave: Mapped[int]
    sick_leave: Mapped[int]     # (1) what type is a number of days?

class Ticket(Base):
    __tablename__ = "tickets"      # (2) table name, plural, like "employees"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    employee_id: Mapped[str]
    description: Mapped[str]
    category: Mapped[str]        # IT / HR / Finance
    priority: Mapped[str]        # low / medium / high / critical
    status: Mapped[str] = mapped_column(default='open')
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

def init_db():
    Base.metadata.create_all(engine)   # creates the tables if they don't exist
