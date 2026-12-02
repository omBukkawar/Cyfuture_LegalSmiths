"""Tolerant JSON parsing for LLM output, shared by the contract analyzer nodes."""
import json
import re
from typing import Any, Dict

import json_repair


def parse_llm_json(raw_text: str) -> Dict[str, Any]:
    """
    Returns the JSON object contained in an LLM reply, or {} if there is none.
    Handles code fences, surrounding prose, unescaped quotes and cut-off output.
    """
    text = re.sub(r"^\s*```(?:json)?|```\s*$", "", (raw_text or "").strip()).strip()
    start = text.find("{")
    if start == -1:
        return {}
    text = text[start:]

    try:
        parsed, _ = json.JSONDecoder(strict=False).raw_decode(text)
    except ValueError:
        try:
            parsed = json_repair.loads(text)
        except Exception:
            return {}
    return parsed if isinstance(parsed, dict) else {}
