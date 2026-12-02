import json
from typing import Dict, Any, List
from services.contract_analyzer.state import ContractAnalyzerState
from models.llm import get_contract_analyzer_llm
from services.json_utils import parse_llm_json

try:
    from langchain.prompts import PromptTemplate
except ImportError:
    class PromptTemplate:
        @classmethod
        def from_template(cls, template: str):
            class _T:
                def __init__(self, t): self.t = t
                def format(self, **kwargs): return self.t.format(**kwargs)
            return _T(template)


SYNTHESIS_PROMPT = """You are an Executive Commercial Counsel and Strategic Negotiator.
Review the extracted operational terms and the grounded risk audit findings below.

Synthesize a comprehensive executive legal summary and prioritized negotiation amendment actions for executive leadership.

Extracted Operational Terms:
Parties: {parties}
Dates: {dates}
Payment Terms: {payment_terms}
Obligations: {obligations}
Termination: {termination}

Risk Audit Findings:
Risk Level: {risk_level}
Red Flags (Verified Findings): {red_flags}
Missing Protections / Omissions: {missing_protections}
Drafting Ambiguities: {mistakes}

Return ONLY a valid JSON object with the following exact keys:
{{
  "title": "A professional executive title, e.g., 'Commercial Contract Risk Audit & Amendment Roadmap: [Agreement Name / Parties]'",
  "plain_summary": "A comprehensive, 3–5 sentence executive summary written in plain everyday English that an executive or CEO can immediately understand. Clearly explain commercial viability, the primary uncapped financial risks (identifying who is indemnifying whom), SLA/performance weaknesses, and exit constraints.",
  "recommendations": "Actionable, numbered negotiation amendments and specific revised clause text recommended before signing or executing this agreement. Address every critical red flag directly."
}}

CRITICAL: Return ONLY valid JSON format. No conversational text outside the JSON.

JSON Summary & Recommendations:"""


def summarize_from_findings(risk: Dict[str, Any]) -> Dict[str, str]:
    """Builds the summary directly from the verified audit when the summary call fails."""
    findings = risk.get("red_flags", []) + risk.get("missing_protections", [])
    amendments = [f"{f.get('title', 'Finding')}: {f['recommendation']}" for f in findings if f.get("recommendation")]
    return {
        "title": "Contract Risk & Liability Analysis Report",
        "plain_summary": risk.get("risk_assessment", {}).get("score_rationale") or "See the findings below.",
        "recommendations": "\n".join(f"{n}. {text}" for n, text in enumerate(amendments, start=1))
        or "No specific amendments were identified.",
    }


def synthesis_formatter_node(state: ContractAnalyzerState) -> ContractAnalyzerState:
    """
    Node 4: Synthesis & Final Comprehensive Formatter Agent.
    Consolidates verified evidence-backed red flags, missing protections, and rubric breakdown.
    """
    if not state.get("is_valid_doc", True):
        error_msg = state.get("doc_error", "Invalid or unreadable document.")
        state["final_analysis"] = {
            "title": "Contract Analysis Error",
            "parties": "No document content available",
            "dates": "No document content available",
            "payment_terms": "No document content available",
            "obligations": "No document content available",
            "termination": "No document content available",
            "mistakes_ambiguities": error_msg,
            "red_flags": [error_msg],
            "missing_protections": [],
            "risk_assessment": {
                "overall_level": "Unknown",
                "score_rationale": error_msg,
                "rubric_breakdown": {}
            },
            "plain_summary": f"Analysis could not proceed: {error_msg}",
            "risk_level": "Unknown",
            "recommendations": "Please ensure the uploaded file contains readable text or OCR.",
            "analysis_metadata": {
                "retrieval_strategy": "failed",
                "document_length": 0
            }
        }
        return state

    extracted = state.get("extracted_terms", {})
    risk = state.get("risk_audit", {})

    print("[Synthesis Node] Synthesizing executive summary and assembling comprehensive audit report...")

    red_flags_list = risk.get("red_flags", [])
    missing_protections_list = risk.get("missing_protections", [])
    mistakes_list = risk.get("mistakes_ambiguities", [])
    risk_assessment = risk.get("risk_assessment", {})

    prompt = PromptTemplate.from_template(SYNTHESIS_PROMPT).format(
        parties=extracted.get("parties", "Not specified"),
        dates=extracted.get("dates", "Not specified"),
        payment_terms=extracted.get("payment_terms", "Not specified"),
        obligations=extracted.get("obligations", "Not specified"),
        termination=extracted.get("termination", "Not specified"),
        risk_level=risk.get("risk_level", "Medium"),
        red_flags=json.dumps(red_flags_list[:12]),
        missing_protections=json.dumps(missing_protections_list[:8]),
        mistakes=json.dumps(mistakes_list[:8]),
    )

    try:
        llm = get_contract_analyzer_llm()
        response = llm.invoke(prompt, max_tokens=6000, reasoning=False)
        synth = parse_llm_json(response.content)

    except Exception as e:
        print(f"[Synthesis Node] Error generating summary: {e}")
        synth = {}

    summary = {**summarize_from_findings(risk), **{k: v for k, v in synth.items() if v}}

    # Final assembled payload
    state["final_analysis"] = {
        "title": summary["title"],
        "parties": extracted.get("parties", "Not specified"),
        "dates": extracted.get("dates", "Not specified"),
        "payment_terms": extracted.get("payment_terms", "Not specified"),
        "obligations": extracted.get("obligations", "Not specified"),
        "termination": extracted.get("termination", "Not specified"),
        "mistakes_ambiguities": mistakes_list if mistakes_list else "None identified",
        "red_flags": red_flags_list,
        "missing_protections": missing_protections_list,
        "risk_assessment": risk_assessment,
        "plain_summary": summary["plain_summary"],
        "risk_level": risk.get("risk_level", "Medium"),
        "recommendations": summary["recommendations"],
        "analysis_metadata": {
            "retrieval_strategy": state.get("retrieval_strategy", "standard"),
            "document_length": state.get("document_length", 0),
            "red_flags_count": len(red_flags_list),
            "missing_protections_count": len(missing_protections_list),
        }
    }

    print(f"[Synthesis Node] Final contract analysis assembled ({len(red_flags_list)} verified red flags, {len(missing_protections_list)} missing protections).")
    return state
