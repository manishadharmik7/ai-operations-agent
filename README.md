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
| Hand-made graph | `AGENT/step6_langgraph_agent.py` | only `StateGraph`; nodes, routing and message handling are written by hand |
| Prebuilt components | `AGENT/step6b_prebuilt_agent.py` (`app`) | `MessagesState`, `ToolNode`, `tools_condition`; tool schemas generated from docstrings |
| One-line agent | `AGENT/step6b_prebuilt_agent.py` (`one_line_app`) | `create_react_agent(model, tools, prompt)` builds the whole ReAct graph |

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

---

## Features (done)

| Step | Feature | File |
|---|---|---|
| 1 | First LLM call: system/user roles, temperature, token usage | `learning/step1_llm_call.py` |
| 2 | Ticket classification (category, priority, team) with JSON mode, Pydantic validation, retries and few-shot rules | `learning/step2_classify.py` |
| 3a | Simple 3-stage tool agent: LLM picks a tool → code runs it → LLM writes the reply | `learning/step3_tool_agent.py` |
| 3b | Official tool calling: JSON tool schemas, function registry, multi-tool agent loop | `AGENT/step3b_tools_api.py` |
| 4 | SQLite database (SQLAlchemy ORM): read tools + a validated `create_ticket` write tool | `AGENT/database.py`, `AGENT/tools.py`, `AGENT/seed.py` |
| 5A | Knowledge base: 11 IT/HR/Finance runbooks (synthetic, with unique details to verify answers come from retrieval) | `data/runbooks/` |
| 5B | Document loader + hand-written sliding-window chunking with overlap | `RAG/chunking.py` |
| 5C | Embeddings (Sentence-Transformers MiniLM), hand-written cosine similarity, semantic search experiment | `learning/step5c_embeddings.py` |
| 5D | Persistent ChromaDB vector store: idempotent upsert ingest, metadata, top-k search | `RAG/vector_store.py` |
| 5E | `search_runbooks` agent tool with a similarity threshold and source citations | `AGENT/tools.py`, `AGENT/step3b_tools_api.py` |
| 5F | Provider-neutral LLM client: OpenAI SDK pointed at Groq's OpenAI-compatible API, configured from `.env`, with retries | `AGENT/llm_client.py` |
| 6A | LangGraph agent built by hand: state with a reducer, `llm`/`tools` nodes, conditional routing, recursion limit | `AGENT/step6_langgraph_agent.py` |
| 6B | Prebuilt LangGraph agents (`ToolNode`, `tools_condition`, `create_react_agent`), tool schemas from docstrings | `AGENT/step6b_prebuilt_agent.py` |
| 6C | Empty-answer handling as a graph node, with a unit test for the router | `AGENT/step6_langgraph_agent.py` |
| 7 | Conversation memory: SQLite checkpointer, one `thread_id` per conversation, isolation test, prompt rules against stale data and fake citations | `AGENT/step7_memory_agent.py` |

### Tools the agent can use

| Tool | Type | What it does |
|---|---|---|
| `get_leave_balance(employee_id)` | Read | Annual and sick leave left for an employee |
| `get_ticket_status(ticket_id)` | Read | Status, priority and category of a ticket |
| `create_ticket(employee_id, description, category, priority)` | **Write** | Creates a ticket after validation |
| `search_runbooks(query)` | Read (RAG) | Top matching runbook chunks with source file and similarity score |

### Safety and reliability

- **Validated writes:** LLM-generated arguments are checked with Pydantic (allowed categories and priorities only), and the employee must exist before anything is saved.
- **No invented IDs:** if the employee ID is missing, the agent asks for it instead of guessing.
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
- [ ] **Step 8 – Human-in-the-loop:** ask for approval before write actions (also prevents duplicate tickets)
- [ ] **Step 9 – FastAPI:** serve the agent as a REST API
- [ ] **Step 10–11 – Multi-agent and MCP**
- [ ] **Step 12 – Evaluation and tracing**

---

## Project structure

```
AGENT/                       the agent
  llm_client.py              LLM connection (provider, model and key from .env)
  tools.py                   the 4 tools the agent can call
  database.py, seed.py       SQLite models and sample data
  step3b_tools_api.py        agent v1: plain Python tool loop (also holds the system prompt)
  step6_langgraph_agent.py   agent v2: hand-made LangGraph graph
  step6b_prebuilt_agent.py   agent v2b: the same with prebuilt LangGraph components
  step7_memory_agent.py      agent v3: v2 + conversation memory  ← the newest version
RAG/                         runbook search
  chunking.py                load and chunk the runbooks
  vector_store.py            embeddings + ChromaDB ingest and search
data/runbooks/               the knowledge base (11 markdown files)
learning/                    earlier exercises that the agent does not use
                             (first LLM call, classifier, toy graph, embedding experiments)
```

The `step*` agent files are kept on purpose: each version builds on the previous one, so the history of the design stays readable. They will be merged into one clean application package when the agent is served through FastAPI.

---

## Tech stack

- **Python 3.11**, managed with **uv**
- **Groq API:** `openai/gpt-oss-20b` / `openai/gpt-oss-120b`, through the **OpenAI SDK** (OpenAI-compatible endpoint, so the provider is a `.env` setting)
- **LangGraph** (`StateGraph`, `ToolNode`, `create_react_agent`, `SqliteSaver` checkpointer) and **LangChain** (`langchain-openai` chat model, message types)
- **Pydantic:** structured output and argument validation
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
uv run AGENT/seed.py
```
This creates `helpdesk.db` with 3 employees (E101, E102, E103) and 5 tickets. To start fresh, delete `helpdesk.db` and run it again.

**4. Build the runbook vector store** (run once, and again after editing runbooks)
```bash
uv run RAG/vector_store.py
```
This embeds the runbooks in `data/runbooks/` and saves them to `chroma_db/`. The first run downloads the embedding model (~90 MB).

**5. Run the agent**
```bash
uv run AGENT/step6_langgraph_agent.py     # LangGraph version (hand-made graph)
uv run AGENT/step6b_prebuilt_agent.py     # prebuilt LangGraph versions, side by side
uv run AGENT/step7_memory_agent.py        # multi-turn chat with memory (delete memory.db to reset)
uv run AGENT/step3b_tools_api.py          # plain Python loop, no framework
```

Run the earlier steps the same way, for example `uv run learning/step2_classify.py`.
