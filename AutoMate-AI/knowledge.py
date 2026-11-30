"""Build an immutable Chroma index from approved PDFs and cite matching pages."""
import hashlib
from pathlib import Path

from agent import ROOT

DIRECTORY = ROOT / "local" / "knowledge"


def collection(name, create=False):
    import chromadb
    client = chromadb.PersistentClient(path=str(DIRECTORY))
    if create:
        return client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})
    return client.get_collection(name)


def index(folder):
    from pypdf import PdfReader
    files = sorted(folder.glob("*.pdf"))
    if not files:
        raise ValueError("Choose a directory containing approved PDF files.")
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    name = "policies-" + digest.hexdigest()[:32]
    target = collection(name, create=True)
    count = 0
    for path in files:
        for page, item in enumerate(PdfReader(path).pages, 1):
            text = " ".join((item.extract_text() or "").split())
            for offset in range(0, len(text), 700):
                passage = text[offset:offset + 800]
                target.upsert(ids=[str(count)], documents=[passage],
                              metadatas=[{"file": path.name, "page": page}])
                count += 1
                if offset + 800 >= len(text):
                    break
    if not count:
        raise ValueError("The PDFs contained no readable text.")
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(mode="w", dir=DIRECTORY, delete=False) as marker:
        marker.write(name)
    Path(marker.name).replace(DIRECTORY / "current")
    return f"Indexed {count} passages from {len(files)} PDF(s)."


def evidence(question):
    marker = DIRECTORY / "current"
    if not marker.exists():
        return []
    target = collection(marker.read_text().strip())
    results = target.query(query_texts=[question], n_results=min(3, target.count()))
    return [f"[{meta['file']}, p. {meta['page']}] {chunk}" for meta, chunk, distance in zip(
        results["metadatas"][0], results["documents"][0], results["distances"][0]) if distance <= 0.65]
