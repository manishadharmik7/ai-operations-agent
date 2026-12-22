from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer
from app.rag.chunking import load_runbooks , build_chunks , RUNBOOK_DIR , CHUNK_SIZE , OVERLAP

DB_DIR = Path(__file__).resolve().parents[2] / "chroma_db"   # project root / chroma_db
COLLECTION_NAME = 'runbooks'
MODEL_NAME =  "sentence-transformers/all-MiniLM-L6-v2"

model = SentenceTransformer(MODEL_NAME)
client = chromadb.PersistentClient(path=str(DB_DIR)) # saves to disk

def get_collection():
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space":"cosine"} , # use cosine distance
    )

def ingest() -> int:
    try:
        client.delete_collection(COLLECTION_NAME)   # start fresh: remove old chunks
    except Exception:
        pass                                        # first run: nothing to delete
    collection = get_collection()
    docs = load_runbooks(RUNBOOK_DIR)
    chunks = build_chunks(docs, CHUNK_SIZE, OVERLAP)
    ids = [c['id'] for c in chunks]
    texts = [c['text'] for c in chunks]
    embeddings = model.encode(texts).tolist()       # Chroma wants normal lists, not numpy
    metadatas = [{"source": c['source'], "chunk_index": c["chunk_index"]} for c in chunks]
    collection.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)
    return collection.count()

def search_runbooks(question: str, k: int=3) -> list[dict]:
    collection = get_collection()
    q_vec = model.encode(question).tolist()
    results = collection.query(query_embeddings=[q_vec], n_results=k)

    # after
    ids = results["ids"][0]
    texts = results["documents"][0]
    metas = results["metadatas"][0]
    distances = results["distances"][0]

    hits = []
    for i in range(len(ids)):
        hits.append({
            "id": ids[i],
            "source": metas[i]["source"],
            "text": texts[i],
            "score": round(1 - distances[i], 3),
        })

    return hits

if __name__ == "__main__":
    count = ingest()
    print("Chunks in DB:", count)
    for q in ["my laptop screen is broken",
              "how long is the guest wifi code valid",
              "I forgot my login"]:
        print("\nQ:", q)
        for hit in search_runbooks(q):
            print(f" {hit['score']} {hit['id']} | {hit['text'][:70]!r}")

        





