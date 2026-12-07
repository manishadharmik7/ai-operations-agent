import operator
from typing import Annotated , TypedDict
from langgraph.graph import StateGraph , START , END

class State(TypedDict):
    messages: Annotated[list, operator.add]   # reducer = ADD new items to the list
    count: int                                # no reducer = REPLACE the old value

def worker(state: State) -> dict:
    new_count = state['count'] + 1
    print(f"worker running, count = {new_count}")
    return {"messages": [f"worked {new_count}"], "count": new_count}

def route(state: State) -> str:
    if state['count'] < 3:
        return "worker"
    else:
        return END

graph = StateGraph(State)
graph.add_node("worker", worker)
graph.add_edge(START, 'worker')
graph.add_conditional_edges("worker", route, ["worker", END])
app = graph.compile()

print(app.get_graph().draw_mermaid())
result = app.invoke({"messages": ["start"], "count": 0})
print(result)