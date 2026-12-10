import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2]))  # project root, so "import app" works
from langchain_core.messages import HumanMessage , SystemMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, create_react_agent, tools_condition

from app.llm_client import chat_model
from app.tools import get_leave_balance, get_ticket_status ,create_ticket, search_runbooks
from step3b_tools_api  import SYSTEM_PROMPT

TOOLS = [ get_leave_balance, get_ticket_status ,create_ticket, search_runbooks]
llm_with_tools = chat_model.bind_tools(TOOLS)

def llm_node(state: MessagesState) -> dict:
    reply = llm_with_tools.invoke([
        SystemMessage(SYSTEM_PROMPT),
        *state["messages"]
    ])
    return {"messages": [reply]}

graph = StateGraph(MessagesState)
graph.add_node("llm", llm_node)
graph.add_node("tools" , ToolNode(TOOLS))
graph.add_edge(START, 'llm')
graph.add_conditional_edges("llm",tools_condition)
graph.add_edge("tools","llm")
app = graph.compile()

one_line_app = create_react_agent(
    model=chat_model,
    tools=TOOLS,
    prompt=SYSTEM_PROMPT
)

if __name__ == "__main__":
    q = "I am E101. How many annual leave days do I have, and how many can I carry forward?"
    for name, graph_app in [("ready-made pieces", app),("one-line agent", one_line_app)]:
        result = graph_app.invoke({'messages': [HumanMessage(q)]},{"recursion_limit": 10})
        print(f"\n### {name}: {len(result['messages'])} messages")
        print(result["messages"][-1].content)
 
    print(one_line_app.get_graph().draw_mermaid())






# if __name__ == "__main__":
#     for q in ["I am E101. How many annual leave days do I have, and how many can I carry forward?",
#               "What is Acme's share price today?"]:
#         result =  app.invoke({'messages': [HumanMessage(q)]},{"recursion_limit": 10})
#         for m in result['messages']:
#             m.pretty_print()
