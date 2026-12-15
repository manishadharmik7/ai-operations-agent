import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))
from app.agent import supervisor_node

questions = [
    "My VPN is not connecting",
    "How many leave days do I have?",
    "My salary was not paid this month",
    "and sick leave?",
    "What's the weather today?",
]
for q in questions:
    print(q, "→", supervisor_node({"messages": [{"role": "user", "content": q}]}))