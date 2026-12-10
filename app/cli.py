"""Chat with the agent in the terminal.

Run from the project root:   uv run python -m app.cli
One thread_id per session, so the agent remembers the conversation (step 7),
and ticket creation waits for your approval (step 8). Type "exit" to quit.
"""
import uuid

from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from app.agent import agent


def ask_human(info: dict) -> str:
    """Show the approval card and return the human's answer."""
    print("\n" + info["question"])
    for tc in info["tool_calls"]:
        print("  ", tc["name"], tc["arguments"])
        if tc["open_tickets"]:
            print("  ⚠ already open in this category:")
            for t in tc["open_tickets"]:
                print(f"     #{t['id']}  {t['description']}")
    return input("Create this ticket? (yes/no): ").strip().lower()


def main() -> None:
    thread_id = f"cli-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10}
    print(f"Helpdesk agent (thread {thread_id}). Type 'exit' to quit.")

    while True:
        question = input("\nYou: ").strip()
        if question.lower() in {"exit", "quit"}:
            break
        if not question:
            continue
        try:
            result = agent.invoke({"messages": [{"role": "user", "content": question}]}, config)
            while "__interrupt__" in result:          # a pause can happen more than once
                answer = ask_human(result["__interrupt__"][0].value)
                result = agent.invoke(Command(resume=answer), config)
            print("\nAgent:", result["messages"][-1]["content"])
        except GraphRecursionError:
            print("\nAgent: Sorry, I could not finish this request.")


if __name__ == "__main__":
    main()
