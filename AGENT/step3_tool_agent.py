from typing import Literal
import groq
from pydantic import BaseModel, Field, ValidationError
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq()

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
class ToolChoice(BaseModel):
    tool_name: Literal["get_leave_balance" , "get_ticket_status" , "none"]
    argument : str = Field(description=" employee ID or ticket ID; empty string if tool_name is none")

def pick_tool(question: str) -> ToolChoice:
    messages=[
        {
            "role" : "system",
            "content" : (
                "You are tool selection assistant.\n"
                "you have to choose which tool to select based on the question asked by the user.\n"
                "Ruless: get_leave_balance → if the question is related to leave balance of an employee.\n"
                "get_ticket_status → if the question is related to ticket status.\n"
                "none: the question needs no tool.\n"
                f"Respond ONLY with a JSON object matching this exact schema:\n{ToolChoice.model_json_schema()}"
            ),
        },
        {
            "role" : "user",
            "content" : f"Select the tool for the following question: {question}"
        }
    ]

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=messages,
        temperature=0,
        response_format={"type": "json_object"},
    )
    raw_content = response.choices[0].message.content

    try:
        return ToolChoice.model_validate_json(raw_content)
    except ValidationError as e:
        print(f"Error validating tool choice: {e}")
        return ToolChoice(tool_name="none", argument="")
    except groq.BadRequestError as e:
        print(f"Bad request error: {e}")
        return ToolChoice(tool_name="none", argument="")

def answer_question(question: str) -> str:
    # Stage 1: LLM picks the tool
    choice = pick_tool(question)
    print("  [tool choosen]", choice)

    # Stage 2: OUR code runs the tool the LLM chose
    if choice.tool_name == "get_leave_balance":
        tool_result = get_leave_balance(choice.argument)
    elif choice.tool_name == "get_ticket_status":
        tool_result = get_ticket_status(choice.argument)
    else:
        tool_result = None
    print("  [tool result]", tool_result)

    # Stage 3: LLM writes a friendly reply using the result
    messages = [
        {
            "role" : "system",
            "content" : 
                "You are a helpful assistant.\n"
                "Answer using ONLY the tool result. If there is an error, explain it politely"
                "If the tool result is None, no tool was needed. Answer normally. If you can't help, say you can check leave balances and ticket statuses."                "Write a short, friendly sentence for an employee. Never show raw data or JSON.\n"
        },
        {
            "role" : "user",
            "content" : f"{question}\nTool result: {tool_result}"
        }
    ]

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=messages,
        temperature=0,
    )
    return response.choices[0].message.content

for question in [
        "What is the leave balance for employee E101?",
        "Can you tell me the status of ticket TICKET002?",
        "How do I reset my password?",
        "What is the leave balance for employee E103?0",
        "Hi, who are you?",
        "What is the leave balance for employee E999?"
        ]:
    print(question)
    print(answer_question(question))

# answer_question("What is the leave balance for employee E101?")
# print(get_leave_balance("E101"))
# print(get_leave_balance("E103"))
# print(get_ticket_status("TICKET002"))
# print(get_ticket_status("TICKET"))