"""The final agent graph: LLM + tools + nudge + human approval, with SQLite memory.

Merged from learning/agent_versions/ (step6 nodes, step7 checkpointer, step8 approval).

    START → supervisor -> llm ──route──► create_ticket?  → approval ──yes──► tools → llm
                            │                              └──no───► llm
                            ├──► other tool calls → tools → llm
                            ├──► empty answer     → nudge → llm
                            └──► final answer     → END
"""
import json
import operator
import sqlite3
from typing import Annotated, Literal, TypedDict
from pydantic import BaseModel, ValidationError

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.llm_client import LLM_MODEL, client
from app.prompts import BASE_RULES, SUPERVISOR_PROMPT, TEAM_PROMPTS, TEAM_TOOLS, TOOL_SCHEMAS
from app.tools import TOOL_FUNCTIONS, find_open_tickets
from langchain_core.runnables import RunnableConfig

MEMORY_DB = "memory.db"
REJECTED_MESSAGE = (
    "The user declined. The ticket was NOT created. Do not call create_ticket again for this request. "
    "Tell the user the ticket was not created, and they can ask again if they change their mind."
)


class State(TypedDict):
    messages: Annotated[list, operator.add]
    agent : str  # ← NEW: "it" / "hr" / "finance" / "general"

class Route(BaseModel):
    agent: Literal['it', 'hr', 'finance', 'general']


def id_was_given(employee_id: str, messages: list) -> bool:
    """True if the user typed this employee ID in any of their own messages."""
    for msg in messages:
        if msg["role"] == "user" and employee_id.lower() in msg["content"].lower():
            return True
    return False

def id_problem(employee_id: str , state: State , config: RunnableConfig) -> str | None:
    """Return an error message if this employee_id is not allowed, else None."""
    logged_in = config["configurable"].get("employee_id")    # None in the CLI
    if logged_in:
        if employee_id.upper() != logged_in:
            return f"You can only access your own data (logged in as {logged_in})."
        else:
            return None

    if not id_was_given(employee_id, state['messages']):
        return "The user has not given this employee ID. Ask the user for their employee ID. Do not guess."
    return None

# ---------- nodes ----------

def supervisor_node(state: State) -> dict: 
    # 1. the text of the latest user message
    question = ""

    for msg in reversed(state['messages']):
        if msg["role"] == "user" :
            question = msg["content"]
            break  

    # 2. ask the LLM to classify (once, after the loop)
    system = SUPERVISOR_PROMPT
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": question}
    ]
    response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=messages,
                temperature=0,
                response_format={"type": "json_object"}  
        )
    reply = response.choices[0].message.content

    # 3. validate; anything wrong → the safe fallback
    try:
        agent = Route.model_validate_json(reply).agent
    except ValidationError:
        print(f" [supervisor] invalid reply, using general: {reply}")
        agent = 'general'

    print(f" [supervisor] → {agent}") 
    return {"agent": agent}


def llm_node(state: State, config: RunnableConfig) -> dict:
    team = state.get("agent", "general")     # .get: old saved threads have no "agent" yet
    print(f" [llm] team = {team}")
    system = TEAM_PROMPTS[team] + BASE_RULES   
    team_tools = [t for t in TOOL_SCHEMAS if t["function"]["name"] in TEAM_TOOLS[team] ]    
    logged_in = config["configurable"].get("employee_id")

    if logged_in:
        system += (f"\n- The user is logged in as employee {logged_in}. "
                   "Use this ID for their own data and never ask for it.")

    messages = [{"role": "system", "content": system}] + state["messages"]
    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=messages,
        tools=team_tools,
        temperature=0,
    )
    msg = response.choices[0].message

    assistant_msg = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        assistant_msg["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in msg.tool_calls
        ]
    return {"messages": [assistant_msg]}


def tools_node(state: State , config: RunnableConfig) -> dict:
    last = state["messages"][-1]
    team = state.get("agent", "general")
    tool_msgs = []
    for tc in last["tool_calls"]:
        name = tc["function"]["name"]
        args = json.loads(tc["function"]["arguments"])
        print(f" [tool] {name} ({args})")
        employee_id = args.get("employee_id")   

        problem = id_problem(employee_id, state, config) if employee_id else None

        if name not in TEAM_TOOLS[team]:                       # 1. wrong team → block
            print(f" [guard] {team} agent blocked from {name}")
            result = {"error": f"The {team} agent cannot use {name}."}
        elif problem:                                          # 2. wrong employee → block
            print(f" [guard] blocked {employee_id}: {problem}")
            result = {"error": problem}
        else:                                                 
            result = TOOL_FUNCTIONS[name](**args)

        
        tool_msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(result)})
    return {"messages": tool_msgs}


def nudge_node(state: State) -> dict:
    print(" [nudge] empty answer, asking the model again")
    return {"messages": [{"role": "user", "content": "Please give your final answer to my question."}]}


def approval_node(state: State, config: RunnableConfig) -> Command[Literal["tools", "llm"]]:    # Code before interrupt() runs again on resume, so keep it read-only.
    last = state["messages"][-1]
    print(" [approval] pausing for a human decision")

    calls = []
    for tc in last["tool_calls"]:
        name = tc["function"]["name"]
        args = json.loads(tc["function"]["arguments"])
        if name == "create_ticket":
            if id_problem(args["employee_id"], state, config):
                return Command(goto="tools") 
            open_tickets = find_open_tickets(args["employee_id"], args["category"])
        else:
            open_tickets = []
        calls.append({"name": name, "arguments": args, "open_tickets": open_tickets})

    answer = interrupt({"question": "Create the ticket?", "tool_calls": calls})
    print(" [approval] human answered:", answer)

    if answer == "yes":
        return Command(goto="tools")

    # Anything except "yes" is a "no" (fail-safe). Every tool_call_id needs a tool answer.
    rejections = [
        {"role": "tool", "tool_call_id": tc["id"], "content": REJECTED_MESSAGE}
        for tc in last["tool_calls"]
    ]
    return Command(goto="llm", update={"messages": rejections})


# ---------- routing ----------

def route(state: State) -> str:
    last = state["messages"][-1]
    if "tool_calls" in last:
        names = [tc["function"]["name"] for tc in last["tool_calls"]]
        if "create_ticket" in names:
            return "approval"
        return "tools"
    if not last["content"].strip():
        return "nudge"
    return END


# ---------- graph ----------

def build_graph() -> StateGraph:
    graph = StateGraph(State)
    graph.add_node("supervisor", supervisor_node)    
    graph.add_node("llm", llm_node)
    graph.add_node("tools", tools_node)
    graph.add_node("nudge", nudge_node)
    graph.add_node("approval", approval_node)
    graph.add_edge(START, "supervisor")
    graph.add_edge('supervisor', "llm")
    graph.add_conditional_edges("llm", route, ["tools", "approval", "nudge", END])
    graph.add_edge("tools", "llm")
    graph.add_edge("nudge", "llm")
    return graph

conn = sqlite3.connect(MEMORY_DB, check_same_thread=False)
agent = build_graph().compile(checkpointer=SqliteSaver(conn))
