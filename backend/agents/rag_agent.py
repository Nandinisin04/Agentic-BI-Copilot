from typing import Any

import chromadb
from llama_index.core import SimpleDirectoryReader
from llama_index.core.node_parser import SentenceSplitter

from core.config import get_settings

settings = get_settings()

COLLECTION_NAME = "business_docs"


class RAGAgent:
    """Retrieves business context to ground SQL generation and insight text.

    Documents are loaded and chunked via LlamaIndex (SimpleDirectoryReader +
    SentenceSplitter), then embedded and stored directly in ChromaDB using
    Chroma's bundled local embedding model (all-MiniLM-L6-v2, ONNX, runs
    fully offline). This deliberately skips LlamaIndex's own embedding/index
    layer, which defaults to calling OpenAI - that would require a second
    paid API key just to run RAG, which this project has no other use for.
    """

    def __init__(self):
        self._client: chromadb.HttpClient | None = None

    @property
    def client(self) -> chromadb.HttpClient:
        if self._client is None:
            self._client = chromadb.HttpClient(
                host=settings.chroma_host, port=settings.chroma_port
            )
        return self._client

    @property
    def collection(self):
        return self.client.get_or_create_collection(COLLECTION_NAME)

    def ingest_documents(self, file_paths: list[str]) -> dict[str, Any]:
        if not file_paths:
            return {"files_ingested": 0, "chunk_count": 0}

        documents = SimpleDirectoryReader(input_files=file_paths).load_data()
        splitter = SentenceSplitter(chunk_size=512, chunk_overlap=50)
        nodes = splitter.get_nodes_from_documents(documents)

        ids, texts, metadatas = [], [], []
        for i, node in enumerate(nodes):
            source = node.metadata.get("file_name", "unknown")
            text = node.get_content().strip()
            if not text:
                continue
            ids.append(f"{source}-{i}-{node.node_id}")
            texts.append(text)
            metadatas.append({"source": source})

        if texts:
            self.collection.upsert(ids=ids, documents=texts, metadatas=metadatas)

        return {"files_ingested": len(file_paths), "chunk_count": len(texts)}

    def retrieve(self, question: str, top_k: int = 3) -> list[dict[str, str]]:
        if self.collection.count() == 0:
            return []

        results = self.collection.query(query_texts=[question], n_results=top_k)
        docs = results.get("documents") or [[]]
        metas = results.get("metadatas") or [[]]

        chunks = []
        for text, meta in zip(docs[0], metas[0]):
            chunks.append({"text": text, "source": (meta or {}).get("source", "unknown")})
        return chunks

    def format_context(self, chunks: list[dict[str, str]]) -> str:
        if not chunks:
            return ""
        parts = [f"[{chunk['source']}]\n{chunk['text']}" for chunk in chunks]
        return "Business Context:\n" + "\n\n".join(parts)
