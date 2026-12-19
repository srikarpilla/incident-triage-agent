import re
import uuid
from pathlib import Path

import chromadb

from knowledge.chunking import CHUNKERS
from knowledge.embedders import get_embedder

RUNBOOK_DIR = Path(__file__).resolve().parent.parent / "data" / "runbooks"


def load_runbooks(folder=RUNBOOK_DIR):
    docs = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text()
        title = text.splitlines()[0].lstrip("# ").strip()
        steps = re.findall(r"^\s*\d+\.\s+(.*)$", text, re.M)
        docs.append({"source": path.name, "title": title, "text": text, "steps": steps})
    return docs


class RunbookStore:
    def __init__(self, folder=RUNBOOK_DIR, chunker="recursive", embedder="tfidf-char", chunk_size=400):
        self.docs = {d["source"]: d for d in load_runbooks(folder)}
        chunk_fn = CHUNKERS[chunker]

        self.texts, self.sources = [], []
        for doc in self.docs.values():
            for chunk in chunk_fn(doc["text"], size=chunk_size):
                self.texts.append(chunk)
                self.sources.append(doc["source"])

        self.embedder = get_embedder(embedder)
        self.embedder.fit(self.texts)

        client = chromadb.EphemeralClient()
        self.name = "runbooks_" + uuid.uuid4().hex[:8]
        self.collection = client.create_collection(self.name, metadata={"hnsw:space": "cosine"})
        self.collection.add(
            ids=[str(i) for i in range(len(self.texts))],
            documents=self.texts,
            embeddings=self.embedder.embed(self.texts).tolist(),
            metadatas=[{"source": s} for s in self.sources],
        )

    def search(self, query, top_k=3):
        n = min(len(self.texts), top_k * 4)
        found = self.collection.query(query_embeddings=self.embedder.embed([query]).tolist(), n_results=n)

        best = {}
        for text, meta, dist in zip(found["documents"][0], found["metadatas"][0], found["distances"][0]):
            source = meta["source"]
            score = round(1 - dist, 3)
            if source not in best or score > best[source]["score"]:
                best[source] = {"source": source, "title": self.docs[source]["title"],
                                "score": score, "snippet": text[:200], "steps": self.docs[source]["steps"]}
        ranked = sorted(best.values(), key=lambda r: -r["score"])
        return ranked[:top_k]
