# DRILL 1
from pydantic import BaseModel , ValidationError
from typing import Literal

class Employee(BaseModel):
    name : str
    department : Literal["IT", "HR", "Finance"]
    level : int

def test_emp():
    emp = Employee(name="John Doe", department="IT", level=3)
    print(emp)
    try:
        emp2 = Employee(name="John Doe", department="Sales", level=3)
        print(emp2)
    except ValidationError as e:
        print(f"Error creating emp2: {e}")

print("Running test_emp()...")
test_emp()

# DRILL 2
def a():
    for i in range(3):
        print(i)
    return "done"

def b():
    for i in range(3):
        print(i)
        return "done"

def c():
    for i in range(3):
        print(i)

print(a()); print(b()); print(c())

# DRILL 3
x = 5
s = ("Hello"
     "World\n"
     f"x is {x}\n"
     "x is {x}")
print(s)

# DRILL 4
prices =  {"apple": 30, "mango": 10}

def get_price(item: str):
    if item in prices:
        return {"item": item, "price": prices[item]}
    return {"error": f"{item} not found"}

print("Running get_price()...")
result = get_price("mango")
print(result)
print(get_price("grapes"))