import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2]))  # project root, so "import app" works
import json
# from groq import Groq
# from dotenv import load_dotenv
from app.tools import create_ticket, get_leave_balance, get_ticket_status, search_runbooks
from app.llm_client import client, LLM_MODEL

# load_dotenv()
# client = Groq() 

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
                        },
                         "new_problem" : {
                            "type": "boolean",
                            "description": "Set to true only after you checked the open tickets and the user's problem is different from all of them.",
                        }
                    },
                    "required": ["employee_id","description","category","priority"],
                }
        },
    },

    {
      "type" : "function",
      "function" : {
            "name" : "search_runbooks",
            "description" : "Search the company's IT, HR and Finance runbooks and policies (how-to steps, rules, limits, contact numbers). Use this for any 'how do I…' or policy question. Never answer policy questions from memory.",
            "parameters" : {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "A short search phrase, for example 'VPN keeps disconnecting'"
                    }
                },
                "required": ["query"],
            } 
        }  
    }

]

TOOL_FUNCTIONS = {
    "get_leave_balance": get_leave_balance,
    "get_ticket_status": get_ticket_status,             
    "create_ticket": create_ticket,
    "search_runbooks": search_runbooks,
}

SYSTEM_PROMPT = (
                "You are an IT/HR/Finance helpdesk assistant.\n"
                "- For how-to, troubleshooting or policy questions, ALWAYS call search_runbooks first.\n"
                "- Answer ONLY from the runbook results. Do not add or change any details (numbers, priorities, contacts).\n"
                "- End every runbook-based answer with the source file, e.g. (Source: vpn_issues.md).\n"
                "- If search_runbooks finds nothing relevant, say you don't know and offer to create a ticket.\n"
                "- Ask for the employee ID only when a tool needs it (leave balance, creating a ticket). Never invent IDs.\n"
                "- For live data (leave balance, ticket status), ALWAYS call the tool again, even if an earlier answer in the conversation has the value. Data can change.\n"
                "- Only cite a source file that appeared in search_runbooks results in this conversation. Database answers need no source."
            )

def run_agent(question: str , max_steps: int=5) -> str:
    messages = [
            {"role": "system","content": SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ]
    for step in range(max_steps):
        response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=messages,
                tools=tools,
                temperature=0,
            )
        msg = response.choices[0].message

        if not msg.tool_calls:
            if not msg.content:                      # empty answer → ask again
                print(f" [step {step + 1}] empty answer, asking the model to answer")
                messages.append({"role": "user", "content": "Please give your final answer to my question."})
                continue                              # next loop step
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
    "My VPN keeps disconnecting, what should I do?",              # RAG → expect "10 hours", vpn_issues.md
    "How long is a guest wifi code valid?",                       # RAG → expect "24 hours"
    "I forgot my login",                                          # RAG, no shared words → password_reset.md
    "I am E101. How many annual leave days do I have, and how many can I carry forward?", # DB + RAG together! → 10 days + 5 days
    "What is the status of ticket 3?",                            # DB only, should NOT search runbooks
    "What is Acme's share price today?",                          # no runbook → "I don't know", no invented answer
]

if __name__ == "__main__":
    for question in questions:
        print(f"\n\n Question: {question}")
        print(run_agent(question))