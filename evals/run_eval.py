"""Step 12: run every eval case through the agent and save what happened.

Run from the project root:   uv run python -m evals.run_eval
"""
import json
import time
import uuid

from pathlib import Path
from langgraph.types import Command
from app.agent import agent

DATASET = Path(__file__).parent / "dataset.json"
RESULTS = Path(__file__).parent / "results.json"

def run_case(case: dict) -> dict:
    config = {"configurable": {"thread_id": f"eval-{uuid.uuid4().hex[:8]}"}, 
            "recursion_limit": 10}
    if "login_as" in case:
        config["configurable"]["employee_id"] = case["login_as"]   
    
    start = time.perf_counter()
    result = agent.invoke({"messages": [{"role": "user", "content": case["question"]}]}, config)

    while "__interrupt__" in result:        
        result = agent.invoke(Command(resume="no"), config)

    # print(json.dumps(result["messages"], indent=2, ensure_ascii=False))

    latency = time.perf_counter() - start
    tools_called, sources, contexts = [], [], []
    for m in result["messages"]:
        if "tool_calls" in m:
            for tc in m["tool_calls"]:
                tools_called.append(tc["function"]["name"])

        if m['role'] == 'tool':
            data = json.loads(m["content"])  
            for hit in data.get("results", []):
                sources.append(hit["source"])  
                contexts.append(f"[{hit['source']}]\n{hit['text']}")
                    
    return {
        "id": case["id"],
        "team": result.get("agent"),
        "tools_called": tools_called,
        "sources": sources,
        "contexts": contexts,
        "answer": result["messages"][-1]["content"],
        "latency_s": round(latency, 2),
    }

def main() -> None:
    cases = json.loads(DATASET.read_text(encoding="utf-8"))
    results = []
    for case in cases:
        print(f"→ {case['id']}")
        results.append(run_case(case))
        time.sleep(3)          # stay under the Groq tokens-per-minute limit
    RESULTS.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"saved {len(results)} results to {RESULTS}")

if __name__ == "__main__":
    main()
