import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))  # project root
from app.agent import tools_node

def fake_state(user_text):
    return {"messages": [
        {"role": "user", "content": user_text},
        {"role": "assistant", "content": "", "tool_calls": [{
            "id": "t1", "type": "function",
            "function": {"name": "get_leave_balance", "arguments": '{"employee_id": "E101"}'}}]},
    ]}

print(tools_node(fake_state("how many leaves are pending?")))         # test A
print(tools_node(fake_state("I am e101, how many leaves are pending?")))  # test B