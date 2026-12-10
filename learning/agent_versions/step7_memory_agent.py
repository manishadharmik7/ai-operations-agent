import sqlite3
from langgraph.errors import GraphRecursionError
from step6_langgraph_agent import graph
from langgraph.checkpoint.sqlite import SqliteSaver

conn = sqlite3.connect("memory.db" , check_same_thread=False)

checkpointer=SqliteSaver(conn)

app = graph.compile(
    checkpointer=checkpointer
)

def chat(question: str , thread_id: str) -> str:
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 10,
    }
    try:
        result = app.invoke(config=config, input={"messages": [{"role": "user", "content": question}]})
        return result["messages"][-1]["content"]
    except GraphRecursionError:
        return "Sorry, I could not finish this request."

if __name__ == "__main__":
    turns = [
        # ("user-1", "Hi, I am E101."),
        ("user-1", "How many annual leave days do I have?"),

        # ("user-2", "Hi, I am E102."),
        # ("user-1", "How many sick leave days do I have?"),
        # ("user-2", "How many sick leave days do I have?"),
    ]
    for thread_id, question in turns:
        print(f"\n[{thread_id}] Q: {question}")
        print(f"[{thread_id}] A:{chat(question, thread_id)}")

    # print("\n--- saved memory of user-1 ---")
    # state = app.get_state({"configurable": {"thread_id": "user-1"}})
    # for m in state.values["messages"]:
    #     print(f"[user-1] {m['role']}: {m['content']}")

    