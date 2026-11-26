# AI Operations Agent (IT/HR Helpdesk)

A tool-calling AI agent that answers employee IT, HR and Finance requests. It checks real company data, creates support tickets, and asks for missing information instead of guessing.

Built **from scratch, step by step, without agent frameworks**, so each part (LLM calls, structured output, tool calling, the agent loop, database access) is written and understood by hand. Framework versions (LangGraph) come later in the roadmap.

> **Status:** in progress. Steps 1–4 are done; RAG is next.

---

## The problem

Employees ask the helpdesk things like:

- "How many leave days do I have left?"
- "What is the status of ticket 3?"
- "My laptop screen is broken, I can't work."
- "How do I reset my password?"

A plain chatbot can't answer these correctly. It has no access to company data, so it **makes up** answers (hallucination). This agent solves that by letting the LLM **request tools**. Our code runs those tools against a real database and gives the results back to the LLM.

---

## How it works

```
User question
   │
   ▼
run_agent()  ──►  LLM (Groq) receives the question + tool schemas
   │                    │
   │        LLM replies with tool_calls, e.g. create_ticket(E102, ..., IT, high)
   │                    │
   ▼                    ▼
Our code runs the tool:  TOOL_FUNCTIONS[name](**args)
   │      ├─ Pydantic validates the LLM's arguments
   │      ├─ checks the employee exists
   │      └─ reads / writes SQLite via SQLAlchemy
   │
   ▼
Tool result is added to the message history (role "tool", linked by tool_call_id)
   │
   ▼
Loop again → LLM writes the final answer (max_steps prevents infinite loops)
```

**Key idea:** the LLM never runs code. It only decides *which* tool to call and *with which arguments*. Our code executes the tool and validates everything first.

---

## Features (done)

| Step | Feature | File |
|---|---|---|
| 1 | First LLM call: system/user roles, temperature, token usage | `LLM/step1_llm_call.py` |
| 2 | Ticket classification (category, priority, team) with JSON mode, Pydantic validation, retries and few-shot rules | `LLM/step2_classify.py` |
| 3a | Simple 3-stage tool agent: LLM picks a tool → code runs it → LLM writes the reply | `AGENT/step3_tool_agent.py` |
| 3b | Official tool calling: JSON tool schemas, function registry, multi-tool agent loop | `AGENT/step3b_tools_api.py` |
| 4 | SQLite database (SQLAlchemy ORM): read tools + a validated `create_ticket` write tool | `AGENT/database.py`, `AGENT/tools.py`, `AGENT/seed.py` |

### Tools the agent can use

| Tool | Type | What it does |
|---|---|---|
| `get_leave_balance(employee_id)` | Read | Annual and sick leave left for an employee |
| `get_ticket_status(ticket_id)` | Read | Status, priority and category of a ticket |
| `create_ticket(employee_id, description, category, priority)` | **Write** | Creates a ticket after validation |

### Safety and reliability

- **Validated writes:** LLM-generated arguments are checked with Pydantic (allowed categories and priorities only), and the employee must exist before anything is saved.
- **No invented IDs:** if the employee ID is missing, the agent asks for it instead of guessing.
- **Errors, not crashes:** tools return error messages (for example "employee E999 not found"), and the LLM explains them to the user.
- **Loop limit:** `max_steps` stops the agent if it keeps calling tools.

---

## Example run

```
Q: I am E102. My laptop screen is broken, I can't work.
 [step 1] create_ticket ({'category': 'IT', 'description': "Laptop screen is broken, I can't work.",
                          'employee_id': 'E102', 'priority': 'high'})
A: I've created ticket #7 for your broken laptop screen. Its status is open with high priority.

Q: My VPN is not working
A: I can help with that. Could you please share your employee ID so I can create a ticket?
```

---

## Roadmap (next)

- [ ] **Step 5 – RAG:** search company runbooks (chunking, embeddings, ChromaDB) with source citations, so policy answers come from real documents
- [ ] **Step 6 – LangGraph:** rebuild the agent loop as a graph with state
- [ ] **Step 7 – Memory:** remember the conversation across turns
- [ ] **Step 8 – Human-in-the-loop:** ask for approval before write actions (also prevents duplicate tickets)
- [ ] **Step 9 – FastAPI:** serve the agent as a REST API
- [ ] **Step 10–11 – Multi-agent and MCP**
- [ ] **Step 12 – Evaluation and tracing**

---

## Tech stack

- **Python 3.11**, managed with **uv**
- **Groq API:** `openai/gpt-oss-20b` / `openai/gpt-oss-120b`
- **Pydantic:** structured output and argument validation
- **SQLAlchemy 2.0 + SQLite:** employee and ticket data
- **python-dotenv:** API key from `.env`

---

## How to run

**1. Install dependencies**
```bash
uv sync
```

**2. Add your API key**

Copy `.env.example` to `.env` and add your Groq API key:
```
GROQ_API_KEY=your_api_key_here
```

**3. Create the database with sample data** (run once, from the project root)
```bash
uv run AGENT/seed.py
```
This creates `helpdesk.db` with 3 employees (E101, E102, E103) and 5 tickets. To start fresh, delete `helpdesk.db` and run it again.

**4. Run the agent**
```bash
uv run AGENT/step3b_tools_api.py
```

Run the earlier steps the same way, for example `uv run LLM/step2_classify.py`.
