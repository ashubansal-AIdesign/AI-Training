"""Two retrievers with the same interface: BM25 keyword search (default) and Qdrant vector search."""
import math, os, re, zlib
from collections import Counter
from pathlib import Path

CORPUS = Path(__file__).parent / "corpus"


def load_docs():
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(CORPUS.glob("*.md"))}


def tokenize(text):
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


class BM25Retriever:
    """Keyword ranking. No downloads, no database: works anywhere."""
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.ids = list(docs)
        self.tf = [Counter(tokenize(t)) for t in docs.values()]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / len(self.len)
        df = Counter(w for c in self.tf for w in c)
        n = len(self.ids)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}

    def search(self, query, k=5):
        q = tokenize(query)
        scores = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for w in q:
                if w in tf:
                    f = tf[w]
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            scores.append(s)
        top = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [{"doc_id": self.ids[i], "score": round(scores[i], 2), "text": self.docs[self.ids[i]]}
                for i in top if scores[i] > 0]


def fastembed_embedder():
    """Real semantic embeddings, run locally (downloads a small model on first use)."""
    from fastembed import TextEmbedding
    model = TextEmbedding("BAAI/bge-small-en-v1.5")
    return lambda texts: [v.tolist() for v in model.embed(texts)]


def hash_embedder(dim=256):
    """Fake embeddings from hashed words. Only for testing the Qdrant plumbing offline."""
    def embed(texts):
        out = []
        for t in texts:
            v = [0.0] * dim
            for w in tokenize(t):
                v[zlib.crc32(w.encode()) % dim] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out
    return embed


class VectorRetriever:
    """Embeds every document into a local Qdrant collection (stored in a folder, no server)."""
    def __init__(self, docs, embed=None, path="qdrant_data", collection="docs"):
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, PointStruct, VectorParams
        self.docs, self.embed, self.collection = docs, embed or fastembed_embedder(), collection
        self.ids = list(docs)
        self.client = QdrantClient(path=path)
        if not self.client.collection_exists(collection):
            vectors = self.embed(list(docs.values()))
            self.client.create_collection(collection, vectors_config=VectorParams(size=len(vectors[0]), distance=Distance.COSINE))
            self.client.upsert(collection, points=[PointStruct(id=i, vector=v, payload={"doc_id": self.ids[i]})
                                                    for i, v in enumerate(vectors)])

    def search(self, query, k=5):
        hits = self.client.query_points(self.collection, query=self.embed([query])[0], limit=k).points
        return [{"doc_id": h.payload["doc_id"], "score": round(h.score, 3), "text": self.docs[h.payload["doc_id"]]}
                for h in hits]


def get_retriever(docs):
    if os.getenv("RETRIEVER", "bm25") == "vector":
        return VectorRetriever(docs)
    return BM25Retriever(docs)
