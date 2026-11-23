import json
from groq import Groq
from dotenv import load_dotenv
from tools import get_leave_balance, get_ticket_status

load_dotenv()
client = Groq() 

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_leave_balance",
            "description": "Get how many leave days (annual and sick) an employee has left.",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string",
                        "description": "Employee ID, for example E101",
                    }
                },
                "required": ["employee_id"],
            },
        },
    },
    
    # ← YOUR TURN: write the same block for get_ticket_status
    #   parameter name: ticket_id, example: TICKET001
    
    {
        "type" : "function",
        "function" : {
            "name" : "get_ticket_status",
            "description" : "Get the status of a ticket.",
            "parameters" : {
                "type" : "object",
                "properties": {
                    "ticket_id": {
                        "type": "string",
                        "description": "Ticket ID, for example TICKET001"
                    }
                },
                "required": ["ticket_id"],
            }
        }
    }
]

# def user_tool(question: str) -> str:
#     messages = [
#         {"role": "system", "content": "You are an IT/HR helpdesk assistant. Use tools when you need data."},
#         {"role": "user", "content": question},
#     ]
#     response = client.chat.completions.create(
#         model="openai/gpt-oss-20b",
#         messages=messages,
#         tools=tools,
#         temperature=0,
#     )
#     msg = response.choices[0].message
#     print("content:", msg.content)
#     print("tool_calls:", msg.tool_calls)
#     return msg


# Name → real Python function (replaces your if/elif)
TOOL_FUNCTIONS = {
    "get_leave_balance": get_leave_balance,
    "get_ticket_status": get_ticket_status,                       # (1)
}

def run_agent(question: str , max_steps: int=5) -> str:
    messages = [
            {"role": "system", "content": "You are an IT/HR helpdesk assistant. Use tools when you need data."},
            {"role": "user", "content": question},
        ]
    for step in range(max_steps):
        response = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=messages,
                tools=tools,
                temperature=0,
            )
        msg = response.choices[0].message

        if not msg.tool_calls:
            print("No tool calls, returning final answer.")
            return msg.content

        # Save the LLM's request in the history (the LLM has no memory!)
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    }
                }
                for tc in msg.tool_calls
            ]
        })

        # Run every requested tool and add its result
        for tc in msg.tool_calls:
            name = tc.function.name
            args = json.loads(tc.function.arguments)
            print(f" [step {step +1}] {name} ({args})")
            result = TOOL_FUNCTIONS[name](**args)  
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,                  # (4)
                "content": json.dumps(result),
            })

    return "Sorry, I could not finish this request."    # safety stop

questions = [
   "How many leave days does E101 have?",
    "Check leave for E101 and the status of TICKET002",
    "Hi, who are you?",
    "What is the leave balance of E999?"
]

for question in questions:
    print(f"\n\n Question: {question}")
    print(run_agent(question))