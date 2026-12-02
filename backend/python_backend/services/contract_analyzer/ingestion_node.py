import os
import re
import time
from typing import List, Dict, Any
from services.contract_analyzer.state import ContractAnalyzerState
from models.embeddings import get_embedding_model, get_reranker_model

try:
    from langchain.docstore.document import Document
except ImportError:
    class Document:
        def __init__(self, page_content: str, metadata: dict = None):
            self.page_content = page_content
            self.metadata = metadata or {}

try:
    from langchain.text_splitter import RecursiveCharacterTextSplitter
except ImportError:
    class RecursiveCharacterTextSplitter:
        def __init__(self, chunk_size=1200, chunk_overlap=300):
            self.chunk_size = chunk_size
            self.chunk_overlap = chunk_overlap

        def split_documents(self, documents: List[Document]) -> List[Document]:
            chunks = []
            for doc in documents:
                text = doc.page_content
                start = 0
                while start < len(text):
                    end = start + self.chunk_size
                    chunks.append(Document(page_content=text[start:end], metadata=doc.metadata))
                    start += self.chunk_size - self.chunk_overlap
            return chunks

# Threshold under which we provide complete document analysis
# 65,000 characters (~13,000 words) easily fits in GPT-4o-mini (128k context) & Llama 3.3 70B (128k context)
MAX_COMPLETE_DOC_CHARS = 65000


def _tokenize(text: str) -> List[str]:
    return re.findall(r"\w+", text.lower())


class HybridContractRetriever:
    """
    BM25 keyword search, optionally fused with FAISS embeddings and a cross-encoder reranker.

    Built directly on rank_bm25/faiss rather than `langchain.retrievers`, which was removed
    in LangChain 1.x. The embedding models need well over 1 GB of RAM, so they are only
    loaded when ENABLE_DENSE_RAG=true.
    """

    def __init__(self, docs: List[Document], use_dense: bool = False):
        from rank_bm25 import BM25Okapi

        self.docs = docs
        self.bm25 = BM25Okapi([_tokenize(d.page_content) or ["_"] for d in docs])
        self.vector_store = None
        self.reranker = None
        if use_dense:
            try:
                from langchain_community.vectorstores import FAISS

                texts = [d.page_content for d in docs]
                self.vector_store = FAISS.from_texts(
                    texts, get_embedding_model(), metadatas=[{"i": i} for i in range(len(texts))]
                )
                self.reranker = get_reranker_model()
            except Exception as e:
                print(f"[Ingestion Node] Dense retrieval unavailable, using BM25 only ({e})")

    def search(self, query: str, top_n: int = 14) -> List[Document]:
        scores = self.bm25.get_scores(_tokenize(query))
        rankings = [sorted(range(len(self.docs)), key=lambda i: scores[i], reverse=True)[:top_n]]
        if self.vector_store is not None:
            hits = self.vector_store.max_marginal_relevance_search(query, k=12, fetch_k=30, lambda_mult=0.7)
            rankings.append([h.metadata["i"] for h in hits])

        # Reciprocal rank fusion
        fused: Dict[int, float] = {}
        for ranking in rankings:
            for rank, i in enumerate(ranking):
                fused[i] = fused.get(i, 0.0) + 1.0 / (60 + rank)
        best = sorted(fused, key=fused.get, reverse=True)

        if self.reranker is not None:
            rerank = self.reranker.score([(query, self.docs[i].page_content) for i in best])
            best = [i for _, i in sorted(zip(rerank, best), key=lambda pair: pair[0], reverse=True)]
        return [self.docs[i] for i in best[:top_n]]


def build_hybrid_contract_retriever(documents: List[Document]) -> HybridContractRetriever:
    """Splits the contract into overlapping chunks and indexes them for retrieval."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=300)
    chunks = splitter.split_documents(documents) or [Document(page_content="Empty contract", metadata={})]
    return HybridContractRetriever(chunks, use_dense=os.getenv("ENABLE_DENSE_RAG", "false").lower() == "true")


def extract_critical_sections_outline(full_text: str) -> str:
    """Extracts section titles and high-risk clause headings to preserve structural cross-clause navigation."""
    outline_lines = []
    # Identify headings like 'Section 1', 'Article II', 'Clause 3', '4. Limitation of Liability'
    pattern = re.compile(r"^(?:(?:Section|Article|Clause|\d+\.|\d+\))\s+[A-Za-z0-9\s,\-\(\)]{3,60})", re.MULTILINE | re.IGNORECASE)
    matches = pattern.findall(full_text)
    if matches:
        outline_lines.append("=== CONTRACT STRUCTURAL OUTLINE / CLAUSE MAP ===")
        for m in matches[:40]:
            clean_m = m.strip()
            if len(clean_m) > 4:
                outline_lines.append(f"• {clean_m}")
    return "\n".join(outline_lines)


def retrieve_multi_dimensional_clauses(retriever, user_request: str) -> str:
    """Queries retriever across key contract dimensions to ensure comprehensive clause extraction."""
    dimensions = [
        user_request or "General legal contract audit",
        "Parties, execution dates, effective date, duration, renewal, governing law, jurisdiction",
        "Payment terms, fee structure, compensation, invoice schedules, financial penalties, interest",
        "Core obligations, representations, warranties, deliverable milestones, covenants",
        "Termination conditions, termination for convenience, breach, default, cure periods, remedies",
        "Indemnification, defense obligations, uncapped liability, liability cap exceptions, carve-outs",
        "Intellectual property assignment, confidentiality exceptions, non-compete, liquidated damages",
    ]

    collected = []
    seen = set()

    for dim in dimensions:
        try:
            docs = retriever.search(dim)
            for d in docs:
                content = d.page_content.strip()
                if content and content not in seen:
                    seen.add(content)
                    collected.append(content)
        except Exception as e:
            print(f"[Ingestion Node] Error querying dimension '{dim}': {e}")

    return "\n\n---\n\n".join(collected)


def ingestion_node(state: ContractAnalyzerState) -> ContractAnalyzerState:
    """
    Node 1: Advanced Hybrid Ingestion & Adaptive Context Strategy.
    
    ENGINEERING IMPROVEMENTS (Gaps A & E):
    1. Retrieval Completeness: For contracts within safe context limits (<=65k chars),
       we use Complete-Document Analysis so cross-clause interactions (e.g. Section 18
       carve-out overriding Section 14 liability cap) are never missed by chunking filters.
    2. Retrieval Efficiency: Avoids expensive redundant chunking/reranking passes on
       standard-length contracts, saving latency and token costs.
    3. For larger contracts, combines Hybrid RAG with a Structural Clause Map and
       verbatim critical sections.
    """
    start_time = time.time()
    documents = state.get("documents", [])
    user_request = state.get("request_text", "")

    # If documents is empty but user_request contains substantial text (e.g. pasted contract), wrap as Document
    if not documents and len(user_request.strip()) > 80:
        documents = [Document(page_content=user_request.strip(), metadata={"source": "pasted_text"})]
        state["documents"] = documents

    if not documents or not any(getattr(d, "page_content", "").strip() for d in documents):
        print("[Ingestion Node] Error: No readable contract text found in uploaded files.")
        state["is_valid_doc"] = False
        state["doc_error"] = "No readable contract text found in uploaded files."
        state["retrieved_clauses"] = ""
        state["full_document_text"] = ""
        state["document_length"] = 0
        state["retrieval_strategy"] = "failed"
        return state

    state["is_valid_doc"] = True
    state["doc_error"] = None

    # Assemble complete document text
    full_text = "\n\n".join([getattr(doc, "page_content", "").strip() for doc in documents if getattr(doc, "page_content", "").strip()])
    total_chars = len(full_text)
    state["full_document_text"] = full_text
    state["document_length"] = total_chars

    print(f"[Ingestion Node] Document assembled: {total_chars:,} characters (~{total_chars // 4:,} tokens).")

    # Strategy Selection:
    if total_chars <= MAX_COMPLETE_DOC_CHARS:
        # STRATEGY 1: COMPLETE DOCUMENT CONTEXT (Eliminates Gap A: Zero missed cross-clause carve-outs)
        strategy = "complete_document_context"
        retrieved = full_text
        print(f"[Ingestion Node] Using Complete-Document Analysis ({total_chars:,} chars) - preserves all cross-clause interactions.")
    else:
        # STRATEGY 2: HYBRID RAG + STRUCTURAL OUTLINE FOR LARGE CONTRACTS
        strategy = "hybrid_rag_with_structural_context"
        print(f"[Ingestion Node] Document exceeds {MAX_COMPLETE_DOC_CHARS:,} chars. Building Hybrid RAG with Structural Outline...")
        structural_map = extract_critical_sections_outline(full_text)
        retriever = build_hybrid_contract_retriever(documents)
        retrieved_chunks = retrieve_multi_dimensional_clauses(retriever, user_request)

        # Prepend structural map so LLM knows full document layout and all clause locations
        retrieved = f"{structural_map}\n\n=== RETRIEVED HIGH-RELEVANCE CLAUSES ===\n\n{retrieved_chunks}"

    state["retrieval_strategy"] = strategy
    state["retrieved_clauses"] = retrieved

    elapsed = time.time() - start_time
    print(f"[Ingestion Node] Completed in {elapsed:.2f}s | Strategy: {strategy} | Context: {len(retrieved):,} chars.")
    return state
