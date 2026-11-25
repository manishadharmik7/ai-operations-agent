import json
from groq import Groq
from dotenv import load_dotenv
from tools import create_ticket, get_leave_balance, get_ticket_status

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
    
    {
        "type" : "function",
        "function" : {
            "name" : "get_ticket_status",
            "description" : "Get the status of a ticket.",
            "parameters" : {
                "type" : "object",
                "properties": {
                    "ticket_id": {
                        "type": "integer",
                        "description": "Ticket ID number, for example 2"
                    }
                },
                "required": ["ticket_id"],
            }
        }
    },

    {
        "type" : "function",
        "function" : {
            "name" : "create_ticket",
            "description" : "Create a new support ticket when an employee reports a problem that IT, HR or Finance must act on. Requires a real employee ID.",
            "parameters" : {
                    "type": "object",
                    "properties": {
                        "employee_id": {
                            "type": "string",
                            "description": "ID of the employee reporting the problem, for example E101. Never invent it." ,
                        },
                        "description" : {
                            "type": "string",
                            "description": "Short summary of the problem in the employee's words, e.g. 'Laptop screen is broken'",
                        },
                        "category" : {
                            "type": "string",
                            "enum": ["IT","HR","Finance"],
                            "description": "Which team should handle it",
                        },
                        "priority" : {
                            "type": "string",
                            "enum": ['low','medium','high','critical'],  
                            "description": "critical = many people or a production system blocked; high = one person can't work; medium = work is slowed; low = a question or small request",
                        }
                    },
                    "required": ["employee_id","description","category","priority"],
                }
        },
    },

]

TOOL_FUNCTIONS = {
    "get_leave_balance": get_leave_balance,
    "get_ticket_status": get_ticket_status,             
    "create_ticket": create_ticket
}

def run_agent(question: str , max_steps: int=5) -> str:
    messages = [
            {
            "role": "system",  
            "content":("You are an IT/HR helpdesk assistant. Use tools when you need data. \n"
              "If you don't know the employee ID, ask for it. Do not invent IDs."
            )},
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

    return "Sorry, I could not finish this request."   

questions = [
   "How many leave days does E101 have?" ,
    "What is the status of ticket 3?" ,
    "Check leave for E102 and ticket 1" ,
    "What is the leave balance of E999?" ,
    "What is the status of ticket 99?",
    "I am E102. My laptop screen is broken, I can't work.",  
    "What is the status of ticket 6?",                        
    "My VPN is not working",    
]


for question in questions:
    print(f"\n\n Question: {question}")
    print(run_agent(question))