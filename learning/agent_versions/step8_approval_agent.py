import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2]))  # project root, so "import app" works
import json
import sqlite3
from langgraph.graph import StateGraph , START , END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import interrupt , Command
from typing import Literal

from step6_langgraph_agent import State , llm_node , tools_node , nudge_node
from app.tools import find_open_tickets

def approval_node(state: State) -> Command[Literal["tools", "llm"]]:
    last = state['messages'][-1]
    print(" [approval] pausing for a human decision")

    calls = []
    for tc in last["tool_calls"]:
        name = tc["function"]["name"]
        args = json.loads(tc["function"]["arguments"])     
        if name == "create_ticket":
            open_tickets = find_open_tickets(args["employee_id"], args["category"])
        else:
            open_tickets = []
        calls.append({"name": name, "arguments": args, "open_tickets": open_tickets})

    answer = interrupt({
        "question" : "Create the ticket?",
        "tool_calls" : calls
    })

    print(" [approval] human answered:", answer)

    if answer == "yes":
        return Command(goto="tools")
    rejections = [
        {
            "role": "tool",
            "tool_call_id": tc["id"],
            "content": "The user declined. The ticket was NOT created. Do not call create_ticket again for this request. Tell the user the ticket was not created, and they can ask again if they change their mind.",
        } 
        for tc in last["tool_calls"]
    ]
    return Command(goto='llm', update={"messages": rejections})

def route(state: State) -> str:
    last = state['messages'][-1]
    if "tool_calls" in last:
        names = [tc['function']['name'] for tc in last['tool_calls']]
        if "create_ticket" in names:
            return "approval"
        else:
            return "tools"
    elif not last["content"].strip():
        return "nudge" 
    else:
        return END

graph = StateGraph(State)
graph.add_node("llm",llm_node)
graph.add_node("tools",tools_node)
graph.add_node("nudge",nudge_node)
graph.add_node("approval",approval_node)
graph.add_edge(START,"llm")
graph.add_conditional_edges("llm" ,route,["tools","approval","nudge",END])
graph.add_edge("tools", "llm")
graph.add_edge("nudge", "llm")

conn = sqlite3.connect("memory.db", check_same_thread=False)
app = graph.compile(checkpointer=SqliteSaver(conn))


if __name__ == "__main__":
    import uuid
    # new thread every run -> no leftover tool_calls from old tests
    thread_id = f"aproval-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10}
    print("thread:", thread_id)

    result = app.invoke(
        {"messages": [{"role": "user", "content": "I am E102. My laptop screen is still broken. Please create a ticket."}]},
        config,
    )

    while "__interrupt__" in result:
        info = result['__interrupt__'][0].value

        print("\n" + info['question'])
        for tc in info['tool_calls']:
            print(" " , tc['name'], tc["arguments"])
            if tc['open_tickets']:
                print("  ⚠ already open in this category:")
                for t in tc['open_tickets']:
                    print(f"     #{t['id']}  {t['description']}")
        answer = input("Create this ticket? (yes/no): ").strip().lower()

        result = app.invoke(Command(resume=answer), config)
    
    print("\nFinal answer:", result["messages"][-1]["content"])
