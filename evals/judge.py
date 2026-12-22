import json
from pathlib import Path
import time
from pydantic import BaseModel , ValidationError
from app.llm_client import client , LLM_MODEL

RESULTS = Path(__file__).parent / "results.json"

JUDGE_PROMPT = """You check an answer for INVENTED facts.

Runbook text (each part starts with its file name in [brackets]):
{context}

Answer:
{answer}

Go through the answer sentence by sentence. For each fact IN THE ANSWER
(step, number, name, link, rule), check if the runbook text says it.
List every fact that the runbook does NOT say in "unsupported".

Missing information does NOT matter. Never list something the answer leaves out.
Ignore: "(Source: file.md)" lines whose file is in [brackets], questions to the user,
offers to create a ticket, and "I couldn't find this information".

faithful = true if "unsupported" is empty.
Reply only with JSON: {{"unsupported": [...], "faithful": true or false, "reason": "one short sentence"}}"""
class Verdict(BaseModel):
    unsupported: list[str]   # facts in the answer that are NOT in the runbook text
    faithful: bool
    reason: str

def judge(answer: str, contexts: list[str]) -> Verdict:
    prompt = JUDGE_PROMPT.format(context="\n--\n".join(contexts), answer=answer)
    reply = client.chat.completions.create(
        model=LLM_MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}]
    )
    text = reply.choices[0].message.content
    return Verdict.model_validate_json(text)

def main() -> None:
    results = json.loads(RESULTS.read_text(encoding='utf-8'))
    judged, faithful = 0, 0

    for res in results:
        if not res['contexts']:
            continue            # skip: no runbook was used
        try:
            verdict = judge(res['answer'],res['contexts'])
        except ValidationError:
            print("⚠️", res["id"], "- judge returned bad JSON")
            continue
        judged +=1
        if verdict.faithful:
            faithful += 1
        print("✅" if verdict.faithful else "❌", res["id"], "-", verdict.reason)
        if verdict.unsupported:
            print("     unsupported:", verdict.unsupported)
        time.sleep(3)       # stay under the Groq rate limit
        
    print("") #IDK What to print
    print(f"\nfaithful: {faithful}/{judged}")

if __name__ == "__main__":
    main()