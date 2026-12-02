from typing import TypedDict, List, Dict, Any, Optional


class ContractAnalyzerState(TypedDict):
    """State object passed across the 4-node contract analyzer agent pipeline."""
    documents: List[Any]
    request_text: str
    is_valid_doc: bool
    doc_error: Optional[str]
    full_document_text: str
    document_length: int
    retrieval_strategy: str
    retrieved_clauses: str
    extracted_terms: Dict[str, Any]
    risk_audit: Dict[str, Any]
    audit_error: Optional[str]
    final_analysis: Dict[str, Any]
