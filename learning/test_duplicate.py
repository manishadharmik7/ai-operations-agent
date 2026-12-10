import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent / "AGENT"))
from tools import create_ticket, find_open_tickets

print(find_open_tickets("E102", "IT"))
print(create_ticket("E102", "Laptop still broken", "IT", "high"))