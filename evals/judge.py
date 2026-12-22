import json
from pathlib import Path
import time
from pydantic import BaseModel , ValidationError
from app.llm_client import client , LLM_MODEL

RESULTS = Path(__file__).parent / "results.json"

JUDGE_PROMPT = """You are a strict grader.
Runbook text (each part starts with its file name in [brackets]):
{context}

Answer to grade:
{answer}

Check only FACTS in the answer: steps, numbers, names, links, rules.
Do NOT count as unsupported:
- a "(Source: file.md)" line, if that file name appears in [brackets] above
- questions to the user, or offers to create a ticket
- saying "I couldn't find this information"
- leaving out runbook facts the user did not ask about
Reply only with JSON: {{"faithful": true or false, "reason": "one short sentence"}}"""

class Verdict(BaseModel):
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
        time.sleep(3)       # stay under the Groq rate limit
        
    print("") #IDK What to print
    print(f"\nfaithful: {faithful}/{judged}")


if __name__ == "__main__":
    main()