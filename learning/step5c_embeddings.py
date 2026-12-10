import sys
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer , util
sys.path.append(str(Path(__file__).resolve().parents[1]))  # project root, so "import app" works
from app.rag.chunking import load_runbooks , build_chunks , RUNBOOK_DIR , CHUNK_SIZE , OVERLAP

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

def cosine(a,b) -> float:
    dotp = np.dot(a,b)
    length_a = np.linalg.norm(a)
    length_b = np.linalg.norm(b)
    return (dotp / (length_a * length_b))

if __name__ == "__main__":
    model = SentenceTransformer(MODEL_NAME)

    # ---- Part 1 ----
    vec = model.encode("I forgot my login")
    print(vec.shape)
    print(vec[:5])

    # ---- Part 2 ----
    query = 'I forgot my login'
    sentences = [
        "How to reset your password",
        "VPN is not connecting",
        "Submit expense claims within 30 days",
        "Annual leave is 20 days per year"
    ]
    query_vec = model.encode(query)
    for sent in sentences :
        s_vec = model.encode(sent)
        score = cosine(query_vec,s_vec)
        print(f"{score:.3f}  {sent}")
        print(util.cos_sim(query_vec, s_vec))

    first_vec = model.encode(sentences[0])
    print("mine:", round(float(cosine(query_vec, first_vec)), 3) ,
       "library:", round(float(util.cos_sim(query_vec, first_vec)), 3))

    # ---- Part 3 ----
    docs = load_runbooks(RUNBOOK_DIR)
    chunks = build_chunks(docs, CHUNK_SIZE, OVERLAP)
    texts = [c["text"] for c in chunks] # list comprehension, from Step 3
    chunk_vecs = model.encode(texts)

    questions = [
        "my laptop screen is broken",
        "how long is the guest wifi code valid",
        "can I work from home 3 days a week",
    ]

    for que in questions:
        print("\nQ:",que)
        q_vec = model.encode(que)
        scores = util.cos_sim(q_vec,chunk_vecs)[0]
        top = scores.argsort(descending=True)[:3]

        for i in top:
            i = int(i)  # tensor → normal int
            print(f" {scores[i]:.3f} {chunks[i]['id']} | {chunks[i]['text'][:80]!r}")


