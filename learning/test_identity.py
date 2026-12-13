import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))
from app.agent import tools_node

state = {
    "messages": [
    {"role": "user", "content": "I am E102. How many leave days do I have?"},
    {"role": "assistant", "content": "", "tool_calls": [{"id": "t1", "type": "function",
    "function": {"name": "get_leave_balance", "arguments": '{"employee_id": "E102"}'}}
    ]},
]}
print("A:", tools_node(state, {"configurable": {"employee_id": "E101"}}))   # API, logged in as E101
print("B:", tools_node(state, {"configurable": {"employee_id": "E102"}}))   # API, logged in as E102
print("C:", tools_node(state, {"configurable": {}}))                         # CLI, no login