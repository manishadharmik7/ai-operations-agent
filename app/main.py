from typing import Literal
from fastapi import FastAPI , HTTPException ,Depends
from langgraph.types import Command
from pydantic import BaseModel
from app.agent import agent  
from app.auth import get_current_employee


app = FastAPI(title='ai-operations-agent')

class ChatRequest(BaseModel):
    thread_id : str
    message : str

class ChatResponse(BaseModel):
    status : str    # "done" or "needs_approval"
    answer : str | None = None # filled when status == "done"
    approval : dict | None = None # filled when status == "needs_approval" (part 3)
    
class ApproveRequest(BaseModel):
    thread_id: str
    answer: Literal['yes','no'] # anything else → 422 automatically

def to_response(result: dict) -> ChatResponse:
    if "__interrupt__"  in result :
        return ChatResponse(status="needs_approval", approval=result["__interrupt__"][0].value)
    return ChatResponse(status="done",answer=result['messages'][-1]["content"])

@app.post("/chat")
def chat(req: ChatRequest, employee_id: str = Depends(get_current_employee)) -> ChatResponse:
    thread_id = f"{employee_id}:{req.thread_id}"
    config = {"configurable": {"thread_id": thread_id, "employee_id": employee_id}, "recursion_limit": 10}    
    result = agent.invoke({"messages" : [{"role": "user", "content":req.message}]}, config)
    return to_response(result)          

@app.post("/chat/approve")
def approve(req: ApproveRequest,employee_id: str = Depends(get_current_employee)) -> ChatResponse:
    thread_id = f"{employee_id}:{req.thread_id}"
    config = {"configurable": {"thread_id": thread_id, "employee_id": employee_id}, "recursion_limit": 10}
    if not agent.get_state(config).next :
        raise HTTPException(status_code=409, detail="Nothing is waiting for approval in this thread.")
    result = agent.invoke(Command(resume=req.answer), config)
    return to_response(result)

@app.get('/health')
def health() -> dict:
    return {"status": "ok"}

