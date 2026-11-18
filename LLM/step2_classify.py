from pydantic import BaseModel, Field , ValidationError
from groq import Groq
from dotenv import load_dotenv
from typing import Literal

load_dotenv()
client = Groq()

class TicketClassification(BaseModel):
    category: Literal["IT", "HR", "Finance"] = Field(description="Category of the ticket")
    priority: Literal["low", "medium", "high", "critical"] = Field(description="Priority of the ticket")
    team : Literal["IT Support", "HR Team", "Finance Team"] = Field(description="Team responsible for handling the ticket")
    summary : str = Field(description="Summary of the ticket")

def classify_ticket(text: str ,max_retries: int = 2) -> TicketClassification:

    messages=[ 
            {
                "role": "system", 
                "content": (
                    "You are a ticket classification assistant.\n"
                    "Rules: salary, payslips and reimbursements → Finance. Leave, policies and hiring → HR.\n"
                    'Example: "Where is my payslip?" → {"category": "Finance", "priority": "low", "team": "Finance Team", "summary": "Payslip request"}\n'
                    f"Respond ONLY with a JSON object matching this exact schema:\n{TicketClassification.model_json_schema()}"
                    ),
            },
            {
                "role": "user", 
                "content": f"Classify the following ticket: {text}"
            }  
        ]
    
    for attempt in range(max_retries+1):    
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
        raw_content = response.choices[0].message.content
        try:
            return TicketClassification.model_validate_json(raw_content)
        except ValidationError as e:
            if attempt == max_retries:
                raise e
            else:
                print(f"Attempt {attempt + 1} failed: {e}. Retrying...")
              
tickets = [
    "I want to reset password for my email account",
    "Can i get a leave on Monday ? I know i dont have paid leaves pending still can i ?",
    "When will i receive my salary ?" ,
    "Server is down, need urgent help",
    "my laptop is fine, I just want to know about my salary slip"
]

for ticket in tickets:
    result = classify_ticket(ticket)
    print(ticket)
    print("  ->",result)