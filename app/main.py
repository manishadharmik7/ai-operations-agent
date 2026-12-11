import uuid
from fastapi import FastAPI
from pydantic import BaseModel
from app.agent import agent            

app = FastAPI(title='ai-operations-agent')

class ChatRequest(BaseModel):
    thread_id : str
    message : str

class ChatResponse(BaseModel):
    status : str    # "done" or "needs_approval"
    answer : str | None = None # filled when status == "done"
    approval : dict | None = None # filled when status == "needs_approval" (part 3)

@app.post("/chat")
def chat(req: ChatRequest) -> ChatResponse:
    config = {"configurable": {"thread_id": req.thread_id}, "recursion_limit": 10}
    result = agent.invoke({"messages" : [{"role": "user", "content":req.message}]}, config)

    if "__interrupt__"  in result :
        return ChatResponse(status="needs_approval", approval=result["__interrupt__"][0].value)
    return ChatResponse(status="done",answer=result['messages'][-1]["content"])




@app.get('/health')
def health() -> dict:
    return {"status": "ok"}

