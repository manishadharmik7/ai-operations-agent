from pathlib import Path

RUNBOOK_DIR = Path(__file__).resolve().parents[2] / "data" / "runbooks"   # project root / data / runbooks
CHUNK_SIZE = 300
OVERLAP = 50

def load_runbooks(folder: Path) -> list[dict]:
    docs = []
    files = folder.glob("*.md")
    for f in files:
        text = f.read_text(encoding="utf-8")
        docs.append({
            'source' : f.name ,
            "text" : text
        })
    return docs

def chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    chunks = []
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")
    steps = chunk_size - overlap
    start = 0
    while (start < len(text)):
        chunk = text[start : start + chunk_size]
        chunks.append(chunk)
        if ((start + chunk_size) >= (len(text))):
            break 
        start = start + steps
    return chunks

def build_chunks(docs: list[dict], chunk_size: int, overlap: int) -> list[dict]:
    all_chunks = []
    for doc in docs:
        piece = chunk_by_section(doc['text'])
        for index, value in enumerate(piece):
            all_chunks.append({
                "id" : f"{doc['source']}#{index}",
                "source" : doc['source'],
                "chunk_index" : index,
                "text" : value
            })
    return all_chunks

def chunk_by_section(text: str) -> list[str]:
    """One chunk per '## ' section, each starting with the runbook title."""
    title =  text.splitlines()[0]   # "# Password Reset"
    parts = text.split("\n## ")     # parts[0] = title + "Applies to/Owner" lines
    chunks = []
    for section in parts[1:]:
        res = title + "\n## " + section
        chunks.append(res.strip())
    return chunks

if __name__ == '__main__':
    print(chunk_text("abcdefghij" , 4, 1)) # expected: ['abcd' , 'defg' , 'ghij]
    
    docs = load_runbooks(RUNBOOK_DIR)
    print("Files loaded:", len(docs))

    chunks = build_chunks( docs , CHUNK_SIZE ,OVERLAP )
    print("Total chunks:", len(chunks))

    for c in chunks[:2]:
        print("----", c['id'])
        print(c['text'])
