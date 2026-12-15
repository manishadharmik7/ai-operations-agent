import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))
from app.agent import tools_node

def state_for(team):
    return {"agent": team, "messages": [
        {"role": "user", "content": "I am E101. How many leave days do I have?"},
        {
            "role": "assistant", 
            "content": "", 
            "tool_calls": [
                {
                    "id": "t1", "type": "function",
                    "function": {"name": "get_leave_balance", "arguments": '{"employee_id": "E101"}'}
                }
            ]},
         ]}

print("IT:", tools_node(state_for("it"), {"configurable": {}}))
print("HR:", tools_node(state_for("hr"), {"configurable": {}}))