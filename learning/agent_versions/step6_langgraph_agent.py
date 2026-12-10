import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2]))  # project root, so "import app" works
import operator
import json
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.errors import GraphRecursionError     # add at the top
from app.llm_client import client, LLM_MODEL
from step3b_tools_api import tools , SYSTEM_PROMPT , TOOL_FUNCTIONS , questions

class State(TypedDict):
    messages: Annotated[list, operator.add]

def llm_node(state: State) -> dict:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + state["messages"]
    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=messages,
        tools=tools,
        temperature=0,
    )
    msg = response.choices[0].message

    assistant_msg = {
                "role": "assistant",
                "content": msg.content or ""
            }
    
    if msg.tool_calls:
        assistant_msg["tool_calls"] = [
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

    return {"messages": [assistant_msg]}

def tools_node(state: State) -> dict:
    last = state['messages'][-1]
    tool_msgs = []
    for tc in last['tool_calls']:
        name = tc["function"]["name"]
        args = tc["function"]["arguments"]
        print(f" [tool] {name} ({args})")
        result = TOOL_FUNCTIONS[name](**json.loads(args))
        tool_msgs.append({
            "role": "tool",
            "tool_call_id": tc['id'],
            "content": json.dumps(result),
        })
    return {"messages": tool_msgs}

def nudge_node(state: State) -> dict:
    print(" [nudge] empty answer, asking the model again")
    return {"messages": [{"role": "user", "content": "Please give your final answer to my question."}]}

def route(state: State) -> str:
    last = state['messages'][-1]
    if "tool_calls" in last:
        return "tools"
    elif not last["content"].strip():
        return "nudge"
    else:
        return END

graph = StateGraph(State)
graph.add_node("llm", llm_node)
graph.add_node("tools", tools_node)
graph.add_node("nudge", nudge_node)
graph.add_edge(START, 'llm')
graph.add_conditional_edges("llm", route, ["tools", "nudge", END])
graph.add_edge("tools", "llm")
graph.add_edge("nudge", "llm")
app = graph.compile()

def run_graph_agent(question: str) -> str:
    try:
        result = app.invoke({"messages": [{"role": "user", "content": question}]}, {"recursion_limit":10})
        return result["messages"][-1]["content"]
    except GraphRecursionError:
        return "Sorry, I could not finish this request."

if __name__ == "__main__":
    # for q in questions:
    #     print("\nQ:", q)
    #     print("A:", run_graph_agent(q))
    print(route({"messages": [{"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]}]}))  # expect: tools
    print(route({"messages": [{"role": "assistant", "content": ""}]}))                               # expect: nudge
    print(route({"messages": [{"role": "assistant", "content": "Here is your answer"}]}))            # expect: __end__
    print(app.get_graph().draw_mermaid())

