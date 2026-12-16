# AI Operations Agent (IT/HR Helpdesk)

A tool-calling AI agent that answers employee IT, HR and Finance requests. It checks real company data, searches company runbooks (RAG) with source citations, creates support tickets, and asks for missing information instead of guessing.

Built **from scratch, step by step**. Steps 1–5 use **no agent framework**, so each part (LLM calls, structured output, tool calling, the agent loop, database access, chunking, embeddings, vector search) is written and understood by hand. Step 6 then **rebuilds the same agent with LangGraph**, first as a hand-made graph and then with LangGraph's prebuilt components, and compares the approaches.

> **Status:** in progress. Steps 1–7 are done; human approval before write actions is next.

---

## The problem

Employees ask the helpdesk things like:

- "How many leave days do I have left?"
- "What is the status of ticket 3?"
- "My laptop screen is broken, I can't work."
- "How do I reset my password?"

A plain chatbot can't answer these correctly. It has no access to company data or company policies, so it **makes up** answers (hallucination). This agent solves that by letting the LLM **request tools**:

- **Data** (leave balances, tickets) comes from a SQL database.
- **Knowledge** (how-to steps, policies, contacts) comes from company runbooks through **RAG**, with the source file cited in the answer.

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
   │      ├─ DB tools: Pydantic validates the arguments, checks the employee
   │      │            exists, reads / writes SQLite via SQLAlchemy
   │      └─ search_runbooks: embeds the query, finds the top-k chunks in
   │                          ChromaDB, drops chunks below a similarity threshold
   │
   ▼
Tool result is added to the message history (role "tool", linked by tool_call_id)
   │
   ▼
Loop again → LLM writes the final answer (max_steps prevents infinite loops)
```

**Key idea:** the LLM never runs code. It only decides *which* tool to call and *with which arguments*. Our code executes the tool and validates everything first.

### RAG pipeline (Step 5)

```
INGEST (once):   runbooks/*.md → chunks (300 chars, 50 overlap) → MiniLM embeddings → ChromaDB (on disk)
QUERY (always):  question → embedding → top-3 chunks (cosine) → score ≥ 0.3 → LLM answers + cites the source
```

This is **agentic RAG**: the LLM decides *when* to search. A ticket question uses only the database, a how-to question uses only the runbooks, and a question like "How many leave days do I have, and how many can I carry forward?" uses **both** in one answer.

### LangGraph version (Step 6)

The same agent loop, rebuilt as a **state graph**:

```
START → llm ──route──► tool_calls?    → tools → llm
                  ├──► empty answer?  → nudge → llm
                  └──► final answer   → END
```

- **State:** the message history, with an `operator.add` reducer, so each node returns only its new messages.
- **Nodes:** `llm` (calls the model with the tools), `tools` (runs the requested tools), `nudge` (asks again when the model returns an empty answer).
- **Conditional edge:** `route` decides the next node at runtime from the LLM's reply.
- **Loop limit:** `recursion_limit=10`, with `GraphRecursionError` caught and turned into a polite reply.

The project contains **three versions** of this agent, from most control to least code:

| Version | File | What LangGraph provides |
|---|---|---|
| Hand-made graph | `learning/agent_versions/step6_langgraph_agent.py` | only `StateGraph`; nodes, routing and message handling are written by hand |
| Prebuilt components | `learning/agent_versions/step6b_prebuilt_agent.py` (`app`) | `MessagesState`, `ToolNode`, `tools_condition`; tool schemas generated from docstrings |
| One-line agent | `learning/agent_versions/step6b_prebuilt_agent.py` (`one_line_app`) | `create_react_agent(model, tools, prompt)` builds the whole ReAct graph |

All three give the same answers. The prebuilt versions are much shorter; the hand-made graph is the easiest place to add custom behaviour (the empty-answer nudge node is an example).

### Conversation memory (Step 7)

An LLM remembers nothing between calls, so the agent has to send the history back. Step 7 adds this **without changing the graph**: the same graph is compiled again with a **checkpointer**.

```
invoke("Hi, I am E101.",           thread_id="user-1")  → state saved under "user-1"
invoke("How many sick days do I have?", thread_id="user-1")  → history loaded → get_leave_balance("E101")
invoke("How many sick days do I have?", thread_id="user-2")  → new thread → "Could you provide your employee ID?"
```

- **Checkpointer:** saves the whole graph state after every step. `SqliteSaver` writes it to `memory.db`, so conversations survive a restart (`InMemorySaver` was used first and loses everything when the program stops).
- **thread_id:** one id per conversation. Threads are isolated, so one user never sees another user's data. Tested with two users whose turns are mixed.
- **The reducer makes it work:** saved messages + the new question are joined by `operator.add`, so the LLM sees the full conversation.

**A bug memory introduced, and the fix:** after adding memory, the agent answered a leave-balance question from an **old tool result** stored in the conversation, and invented a citation (`leave_balance.md`, which does not exist). Memory had brought stale data into the prompt. Two system prompt rules fixed it:

- live data (leave balance, ticket status) must always come from a **fresh tool call**, because data can change;
- a source may only be cited if it appeared in `search_runbooks` results; database answers need no source.

After the fix, the employee ID comes from memory and the number comes from the database.

### Human approval before write actions (Step 8)

Reading data is safe; creating a ticket is not, because a wrong or duplicate ticket reaches a real team. Step 8 adds a **human-in-the-loop** step: the graph pauses before `create_ticket` and waits for a person to approve it.

```
START → llm ──route──► create_ticket?  → approval ──yes──► tools → llm
                  │                              └──no───► llm   (told "the user declined")
                  ├──► other tool calls → tools → llm
                  ├──► empty answer     → nudge → llm
                  └──► final answer     → END
```

- **Pause:** the `approval` node calls `interrupt()`. The graph stops, the checkpointer saves the state to `memory.db`, and `invoke()` returns with an `__interrupt__` payload: the tool name, its arguments, and the employee's open tickets in that category.
- **Resume:** the program asks the human, then calls `invoke(Command(resume=answer), config)` with the **same `thread_id`**. LangGraph reloads the saved state and re-runs the `approval` node, where `interrupt()` now returns the answer. No extra LLM call is needed for the pause or the resume.
- **Yes:** `Command(goto="tools")`, so the ticket is created.
- **No (or anything that is not "yes"):** no tool runs. The node adds one `tool` message **for every `tool_call_id`** ("The user declined. The ticket was NOT created...") and goes back to `llm`, which explains it to the user. Every tool call needs a tool answer, or the next LLM request fails. Treating unclear answers as "no" is the fail-safe choice.
- **Several pauses:** the program resumes in a `while` loop, so a second approval in the same request is handled too.

Example (real output):
```
Create the ticket?
  create_ticket {'category': 'IT', 'description': 'Laptop screen is still broken', 'employee_id': 'E102', 'priority': 'high', ...}
  ⚠ already open in this category:
     #6  Laptop screen is broken, cannot work.
     #8  Laptop screen is broken and I can't work
Create this ticket? (yes/no): no

Final answer: I'm sorry, but the ticket was not created. If you'd like to try again, just let me know.
```

**Duplicate tickets: three designs, found by testing.** The same broken laptop had produced three tickets, so a duplicate check was added. It took three versions:

1. **Code rule: same employee + same category = duplicate.** Testing showed it was too strict: "laptop still broken" was blocked by an unrelated open ticket, "Network Lost". One person can have two real IT problems.
2. **The tool returns all open tickets in the category, and the LLM compares the descriptions.** A `new_problem` flag lets the LLM create the ticket when the problem is different. Testing showed the LLM set `new_problem=true` on its **first** call, without looking, so the check was skipped.
3. **The open tickets are shown to the human on the approval card.** The tool still checks, but the final decision is made by the person, who can see `#8 Laptop screen is broken` and say no. The LLM cannot skip this step.

The lesson: a rule in a prompt or a tool description is a **request**; a rule in code, or a human check the model cannot skip, is a **guarantee**. The agent now has three layers: validation in code, the LLM's judgement, and human approval.

### REST API with login (Step 9)

The agent is served as a REST API with **FastAPI**, so a website, a chat app or another service can use it over HTTP. Interactive docs are generated at `/docs`.

| Endpoint | What it does | Status codes |
|---|---|---|
| `GET /health` | Health check | 200 |
| `POST /chat` | Send a message: `{"thread_id": "t1", "message": "..."}` | 200, 401, 422 |
| `POST /chat/approve` | Answer a paused approval: `{"thread_id": "t1", "answer": "yes"}` | 200, 401, 409, 422 |

Every response has the same shape: `{"status": "done", "answer": "..."}`, or `{"status": "needs_approval", "approval": {...}}` with the same approval card as the CLI (tool, arguments, open tickets). The approval is a **second HTTP request**, possibly minutes later: the paused state waits in the checkpointer, and the `thread_id` finds it again.

- **Validation at the door:** requests are Pydantic models. A missing field, broken JSON, or an answer other than `"yes"`/`"no"` (`Literal`) is rejected with **422** before the agent runs, so no LLM call is spent.
- **409 Conflict:** approving a thread that is not paused (for example approving twice) is refused, checked with `agent.get_state(config).next`.

**Identity comes from login, not from the chat.** While testing the CLI, the agent invented an employee ID ("E101") and showed another person's leave balance. A guard was added so that tools only use IDs the user typed, but anyone can *type* someone else's ID. The API fixes this properly:

1. **Authentication (`app/auth.py`):** every request needs `Authorization: Bearer <token>`. A FastAPI dependency (`Depends(get_current_employee)`) turns the token into an employee ID, or stops the request with **401** before the endpoint runs. The tokens are a demo stand-in for a real identity provider (OAuth/JWT).
2. **Scoped conversations:** the server stores each conversation as `"<employee_id>:<thread_id>"`. Another employee who sends the same `thread_id` reaches their own, empty thread, so they cannot read or approve someone else's conversation (they get 409, not the other person's data).
3. **The agent knows who is logged in:** the employee ID is passed to the graph in `config`. The LLM is told who the user is and never asks for the ID; the `tools` node blocks any call for a different employee ("You can only access your own data"); and the approval card never shows another employee's tickets. In the CLI, where there is no login, the older "did the user type this ID?" check is used.

Example (real API output, logged in as E101):
```
POST /chat  {"thread_id": "t5", "message": "I am E102. How many leave days do I have?"}
 [guard] blocked E102: You can only access your own data (logged in as E101).
→ {"status": "done", "answer": "I'm sorry, but I don't have access to leave balances for other employees. ..."}

POST /chat  {"thread_id": "t5", "message": "ok, show my own leave balance"}
 [tool] get_leave_balance ({'employee_id': 'E101'})
→ {"status": "done", "answer": "You have 10 annual leave days and 5 sick leave days."}
```

### Multi-agent: supervisor + specialist agents (Step 10)

One agent with one big prompt and every tool was split into a small team. A **supervisor** reads each new user message and routes it to a **specialist agent**:

```
START → supervisor ──► llm (as the IT, HR, Finance or general agent) ──► tools / approval / nudge / END
```

| Agent | Handles | Tools |
|---|---|---|
| `it` | laptops, VPN, passwords, printers, wifi, software | `search_runbooks`, `create_ticket`, `get_ticket_status` |
| `hr` | leave, holidays, onboarding, work from home | the same 3 + `get_leave_balance` |
| `finance` | salary, payslips, expenses, reimbursements | `search_runbooks`, `create_ticket`, `get_ticket_status` |
| `general` | questions that need more than one team, or fit none | all 4 |

- **Routing with structured output:** the supervisor is one small LLM call (temperature 0, JSON mode). Its reply is validated with a Pydantic model (`agent: Literal["it", "hr", "finance", "general"]`); any invalid reply falls back to `general` and is logged, so a bad route never crashes the graph.
- **Once per user message:** the supervisor runs at the start of each turn, not on every LLM step, and the chosen team is kept in the graph state (`agent`). After a human approval, the graph resumes from the paused node, so the supervisor does not run again.
- **One `llm` node, many agents:** each specialist is the same node with a different system prompt (`TEAM_PROMPTS[team]` + the shared `BASE_RULES`) and a different tool list (`TEAM_TOOLS[team]`). This keeps the graph small and every safety rule shared.
- **Least privilege, enforced in code:** each agent only *sees* its own tools in the schema (a request to the LLM), and the `tools` node *blocks* any other tool name (a guarantee), the same way the ID guard works. For example, the IT agent cannot read leave balances.
- **Mixed questions:** a message like "my VPN is broken, and how many leave days do I have?" needs two teams. The supervisor sends it to `general`, which has every tool, so both halves are answered. A larger system would split the question and merge the answers, at the cost of more LLM calls.
- **Cost:** one extra small LLM call per user message (the supervisor).

Example (real CLI output):
```
You: How many leave days do I have? I am E101.
 [supervisor] → hr
 [tool] get_leave_balance ({'employee_id': 'E101'})
Agent: You have 10 annual leave days and 5 sick leave days remaining.

You: My VPN is broken, and how many leave days do I have? I am E101.
 [supervisor] → general
 [tool] search_runbooks ({'query': 'VPN broken'})
 [tool] get_leave_balance ({'employee_id': 'E101'})
Agent: **VPN Issue** 1. Check your internet first ... (Source: vpn_issues.md)
       **Leave Balance** Annual leave remaining: 10 days, Sick leave remaining: 5 days
```
A no-LLM test (`learning/test_team_tools.py`) shows the code guard working: the same `get_leave_balance` call is blocked for the IT agent ("The it agent cannot use get_leave_balance.") and runs for the HR agent.

### MCP server: the tools for any AI app (Step 11)

The helpdesk tools are also served as an **MCP (Model Context Protocol) server**, so any MCP client (Claude Desktop, VS Code, the MCP Inspector, another agent) can find and call them, without custom integration code. `app/mcp_server.py` is a thin adapter: it uses the same functions as the agent, from `app/tools.py`.

```
MCP client (Inspector, Claude Desktop, ...)
      │  JSON-RPC over stdio
      ▼
app/mcp_server.py    identity from EMPLOYEE_ID, "my" tools only
      │
      ▼
app/tools.py         the same tools the agent uses
```

| MCP tool | What it does |
|---|---|
| `search_runbooks(query)` | Searches the company runbooks (public company information) |
| `get_my_leave_balance()` | Leave balance of the logged-in employee; it takes **no employee ID** |
| `get_my_ticket_status(ticket_id)` | Status of a ticket, only if it belongs to the logged-in employee |

- **Schemas from the code:** the MCP SDK builds each tool's schema from its type hints and docstring, so the docstrings are the descriptions other apps' LLMs read.
- **Each entry point checks identity itself.** Testing in the MCP Inspector showed that the first version let anyone read any employee's leave balance: the MCP path calls `app/tools.py` directly, so the agent's guards never run. The server now gets the employee ID from the `EMPLOYEE_ID` environment variable, set by the client that starts it, and **refuses to start without it** (fail-safe, instead of running as "nobody").
- **Remove the parameter instead of validating it:** `get_my_leave_balance` has no employee ID argument, so a client's LLM cannot ask for someone else's data. Tickets are checked against their owner.
- **No write tools over MCP:** `create_ticket` is not exposed, because MCP has no human-approval step like the agent's. Writes stay behind the agent's approval.
- **stdio transport:** the server runs on the user's computer, started by the client. A remote server over HTTP would use OAuth tokens instead.

Example (MCP Inspector, started with `EMPLOYEE_ID=E101`):
```
get_my_leave_balance()        → {"employee_id": "E101", "name": "Manisha", "annual_leave": 10, "sick_leave": 5}
get_my_ticket_status(1)       → {"ticket_id": 1, "employee_id": "E101", "description": "VPN not connecting", ...}
get_my_ticket_status(2)       → {"error": "You can only see your own tickets."}
started without EMPLOYEE_ID   → the server exits: "Set EMPLOYEE_ID, for example EMPLOYEE_ID=E101"
```

---

## Features (done)

| Step | Feature | File |
|---|---|---|
| 1 | First LLM call: system/user roles, temperature, token usage | `learning/step1_llm_call.py` |
| 2 | Ticket classification (category, priority, team) with JSON mode, Pydantic validation, retries and few-shot rules | `learning/step2_classify.py` |
| 3a | Simple 3-stage tool agent: LLM picks a tool → code runs it → LLM writes the reply | `learning/step3_tool_agent.py` |
| 3b | Official tool calling: JSON tool schemas, function registry, multi-tool agent loop | `learning/agent_versions/step3b_tools_api.py` |
| 4 | SQLite database (SQLAlchemy ORM): read tools + a validated `create_ticket` write tool | `app/database.py`, `app/tools.py`, `app/seed.py` |
| 5A | Knowledge base: 11 IT/HR/Finance runbooks (synthetic, with unique details to verify answers come from retrieval) | `data/runbooks/` |
| 5B | Document loader + hand-written sliding-window chunking with overlap | `app/rag/chunking.py` |
| 5C | Embeddings (Sentence-Transformers MiniLM), hand-written cosine similarity, semantic search experiment | `learning/step5c_embeddings.py` |
| 5D | Persistent ChromaDB vector store: idempotent upsert ingest, metadata, top-k search | `app/rag/vector_store.py` |
| 5E | `search_runbooks` agent tool with a similarity threshold and source citations | `app/tools.py`, `learning/agent_versions/step3b_tools_api.py` |
| 5F | Provider-neutral LLM client: OpenAI SDK pointed at Groq's OpenAI-compatible API, configured from `.env`, with retries | `app/llm_client.py` |
| 6A | LangGraph agent built by hand: state with a reducer, `llm`/`tools` nodes, conditional routing, recursion limit | `learning/agent_versions/step6_langgraph_agent.py` |
| 6B | Prebuilt LangGraph agents (`ToolNode`, `tools_condition`, `create_react_agent`), tool schemas from docstrings | `learning/agent_versions/step6b_prebuilt_agent.py` |
| 6C | Empty-answer handling as a graph node, with a unit test for the router | `learning/agent_versions/step6_langgraph_agent.py` |
| 7 | Conversation memory: SQLite checkpointer, one `thread_id` per conversation, isolation test, prompt rules against stale data and fake citations | `learning/agent_versions/step7_memory_agent.py`, final: `app/agent.py` |
| 8 | Human approval before `create_ticket`: `interrupt()` + `Command(resume=...)`, reject path with a tool message per tool call, open tickets shown on the approval card, duplicate-ticket check | `learning/agent_versions/step8_approval_agent.py`, final: `app/agent.py`, `app/cli.py` |
| 9 | FastAPI REST API: `/chat` and `/chat/approve` (approval over HTTP), Pydantic request/response models, bearer-token login, conversations scoped per employee, the agent only accesses the logged-in employee's data | `app/main.py`, `app/auth.py`, `app/agent.py` |
| 10 | Multi-agent: a supervisor routes each message (structured output + Pydantic, fallback to `general`) to IT, HR, Finance or general agents, each with its own prompt and a least-privilege tool list enforced in the `tools` node | `app/agent.py`, `app/prompts.py`, `learning/test_supervisor.py`, `learning/test_team_tools.py` |
| 11 | MCP server (stdio): runbook search, the logged-in employee's leave balance and tickets; identity from `EMPLOYEE_ID`, refuses to start without it; no write tools; tested in the MCP Inspector | `app/mcp_server.py` |

### Tools the agent can use

| Tool | Type | What it does |
|---|---|---|
| `get_leave_balance(employee_id)` | Read | Annual and sick leave left for an employee |
| `get_ticket_status(ticket_id)` | Read | Status, priority and category of a ticket |
| `create_ticket(employee_id, description, category, priority, new_problem=False)` | **Write** | Creates a ticket after validation, a duplicate check and **human approval** |
| `search_runbooks(query)` | Read (RAG) | Top matching runbook chunks with source file and similarity score |

### Safety and reliability

- **Human approval for writes:** the graph pauses before `create_ticket`; nothing is written until a person types "yes". Any other answer counts as "no".
- **Duplicate check:** before a ticket is saved, the employee's open tickets in the same category are checked, and they are also shown to the human on the approval card.
- **Validated writes:** LLM-generated arguments are checked with Pydantic (allowed categories and priorities only), and the employee must exist before anything is saved.
- **Identity at every entry point (MCP):** the MCP server does not rely on the agent's guards. It takes the employee ID from its environment, refuses to start without one, and its tools never accept an employee ID.
- **Least-privilege agents:** each specialist agent only sees its own tools, and the `tools` node blocks any other tool name in code (for example, the IT agent cannot read leave balances).
- **Identity from login (API):** the employee ID comes from the bearer token, never from the message. Tools and the approval card only ever use the logged-in employee's data, and conversations are scoped per employee.
- **No invented IDs (CLI):** a code guard blocks any employee ID the user did not type, and the agent asks for it instead of guessing.
- **Errors, not crashes:** tools return error messages (for example "employee E999 not found"), and the LLM explains them to the user.
- **Loop limit:** `max_steps` (plain loop) and `recursion_limit` (LangGraph) stop the agent if it keeps calling tools.
- **Fresh data, real sources:** with memory on, live data is always fetched again with a tool, and only sources that were actually retrieved can be cited.
- **Isolated conversations:** each conversation has its own `thread_id`, so memory never leaks between users.
- **Safe enum values:** `create_ticket` uses `Literal` types, so the generated tool schema only allows valid categories and priorities.
- **Grounded answers:** for how-to and policy questions, the system prompt requires answering only from retrieved runbook text and citing the source file.
- **Similarity threshold:** chunks scoring below 0.3 are dropped, so unrelated questions get "I don't know" instead of an answer built from random text.
- **No empty replies:** if the model returns an empty answer, the agent asks it again (a `nudge` node in the graph version) instead of returning nothing.

---

## Example run (real output)

```
Q: I am E101. How many annual leave days do I have, and how many can I carry forward?
 [step 1] search_runbooks ({'query': 'annual leave carry forward policy'})
 [step 2] get_leave_balance ({'employee_id': 'E101'})
A: You have 10 annual leave days remaining. According to the leave policy, you can carry
   forward up to 5 unused annual leave days to the next year. (Source: leave_policy.md)

Q: How long is a guest wifi code valid?
 [step 1] search_runbooks ({'query': 'guest wifi code valid length'})
A: A guest Wi-Fi code is valid for 24 hours only. (Source: guest_wifi.md)

Q: What is Acme's share price today?
 [step 1] search_runbooks ({'query': 'Acme share price today'})
A: I'm sorry, but I don't have that information. I can create a support ticket to look
   into it for you. Could you please provide your employee ID?
```

The first answer combines **live data from SQL** (10 days) with **policy from RAG** (5 days carry forward). The last one shows the similarity threshold at work: no relevant runbook, so no invented answer.

---

## Roadmap (next)

- [x] **Step 5 – RAG:** search company runbooks (chunking, embeddings, ChromaDB) with source citations
- [x] **Step 6 – LangGraph:** rebuild the agent loop as a graph with state, then compare with prebuilt agents
- [x] **Step 7 – Memory:** remember the conversation across turns (and across restarts)
- [x] **Step 8 – Human-in-the-loop:** ask for approval before write actions (also prevents duplicate tickets)
- [x] **Step 9 – FastAPI:** serve the agent as a REST API, with login and approval over HTTP
- [x] **Step 10 – Multi-agent:** a supervisor routes to IT, HR and Finance agents with least-privilege tools
- [x] **Step 11 – MCP server:** expose the tools to any AI app, with identity and read-only tools
- [ ] **Step 12 – Evaluation and tracing**

---

## Project structure

```
app/                         the application
  main.py                    FastAPI app: /chat, /chat/approve, /health   ← the API
  auth.py                    bearer-token login (demo tokens) → employee ID
  cli.py                     terminal chat: memory + approval prompts   ← quickest way to try it
  agent.py                   the final LangGraph graph (supervisor, llm, tools, nudge, approval) + SQLite memory
  prompts.py                 supervisor prompt, team prompts + shared rules, team tool lists, tool schemas
  tools.py                   the 4 tools + the tool registry + find_open_tickets helper
  llm_client.py              LLM connection (provider, model and key from .env)
  mcp_server.py              MCP server (stdio): the tools for any MCP client
  database.py, seed.py       SQLite models and sample data
  rag/
    chunking.py              load and chunk the runbooks
    vector_store.py          embeddings + ChromaDB ingest and search
data/runbooks/               the knowledge base (11 markdown files)
learning/                    exercises and earlier versions; the app does not import them
  agent_versions/            the agent as it grew, one file per step:
    step3b_tools_api.py        v1: plain Python tool loop
    step6_langgraph_agent.py   v2: hand-made LangGraph graph
    step6b_prebuilt_agent.py   v2b: the same with prebuilt LangGraph components
    step7_memory_agent.py      v3: + conversation memory
    step8_approval_agent.py    v4: + human approval  (merged into app/agent.py)
  step1_llm_call.py, step2_classify.py, ...   first LLM call, classifier, toy graph, embeddings
```

The `learning/agent_versions/` files are kept on purpose, so the history of the design stays readable: each one builds on the previous version. The final code lives in `app/`, which is a Python package, so its modules import each other as `app.tools`, `app.agent`, and so on.

---

## Tech stack

- **Python 3.11**, managed with **uv**
- **Groq API:** `openai/gpt-oss-20b` / `openai/gpt-oss-120b`, through the **OpenAI SDK** (OpenAI-compatible endpoint, so the provider is a `.env` setting)
- **LangGraph** (`StateGraph`, `ToolNode`, `create_react_agent`, `SqliteSaver` checkpointer, `interrupt` / `Command` for human approval) and **LangChain** (`langchain-openai` chat model, message types)
- **MCP Python SDK** (`MCPServer`, called FastMCP in SDK v1): MCP server over stdio; tested with the **MCP Inspector**
- **FastAPI + Uvicorn:** REST API, dependency injection for login, automatic OpenAPI docs
- **Pydantic:** structured output, argument validation, API request/response models
- **SQLAlchemy 2.0 + SQLite:** employee and ticket data
- **Sentence-Transformers** (`all-MiniLM-L6-v2`): local embeddings, 384 dimensions
- **ChromaDB:** persistent vector store with cosine similarity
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
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=your_api_key_here
LLM_MODEL=openai/gpt-oss-20b
GROQ_API_KEY=your_api_key_here   # only used by the early scripts (Steps 1–3a), which call the Groq SDK directly
```

**3. Create the database with sample data** (run once, from the project root)
```bash
uv run python -m app.seed
```
This creates `helpdesk.db` with 3 employees (E101, E102, E103) and 5 tickets. To start fresh, delete `helpdesk.db` and run it again.

**4. Build the runbook vector store** (run once, and again after editing runbooks)
```bash
uv run python -m app.rag.vector_store
```
This embeds the runbooks in `data/runbooks/` and saves them to `chroma_db/`. The first run downloads the embedding model (~90 MB).

**5. Chat with the agent**
```bash
uv run python -m app.cli
```
Ask questions in the terminal. The agent remembers the conversation, and asks you to type `yes` before it creates a ticket. Type `exit` to quit. Conversations are saved in `memory.db` (delete it to reset).

`python -m` runs a module inside the `app` package, so always start it from the project root.

**6. Run the REST API**
```bash
uv run uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs, click **Authorize** and enter a demo token (`token-e101`, `token-e102` or `token-e103`), then try `POST /chat`. If the answer has `"status": "needs_approval"`, send `POST /chat/approve` with the same `thread_id` and `"yes"` or `"no"`.

**7. Run the MCP server** (needs Node.js for the Inspector)
```bash
npx @modelcontextprotocol/inspector@latest -e EMPLOYEE_ID=E101 uv run python -m app.mcp_server
```
The MCP Inspector opens in the browser. Connect, open **Tools**, and run `get_my_leave_balance` or `search_runbooks`. To use it from an MCP client such as Claude Desktop, add the same command to the client's config, with `"env": {"EMPLOYEE_ID": "E101"}`.

**Earlier versions** (kept for learning, run from the project root):
```bash
uv run learning/agent_versions/step8_approval_agent.py   # v4: one fixed question + approval
uv run learning/agent_versions/step6_langgraph_agent.py  # v2: hand-made graph
uv run learning/agent_versions/step6b_prebuilt_agent.py  # v2b: prebuilt LangGraph versions
uv run learning/agent_versions/step3b_tools_api.py       # v1: plain Python loop, no framework
uv run learning/step2_classify.py                        # early exercises
```
