"""Shared helpers for agent LLM interactions."""
import json
import re
from typing import Any, Dict, Optional

from providers.llm.base import LLMMessage


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Extract the first JSON object/array from LLM output.

    Handles markdown code fences and surrounding prose.
    """
    if not text:
        return None
    # Strip code fences
    cleaned = re.sub(r"```(?:json)?", "", text)
    # Try direct parse first
    try:
        return json.loads(cleaned.strip())
    except json.JSONDecodeError:
        pass
    # Find first balanced {...} or [...]
    for opener, closer in (("{", "}"), ("[", "]")):
        start = cleaned.find(opener)
        if start == -1:
            continue
        depth = 0
        for i in range(start, len(cleaned)):
            ch = cleaned[i]
            if ch == opener:
                depth += 1
            elif ch == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(cleaned[start:i + 1])
                    except json.JSONDecodeError:
                        break
    return None


def messages(system: str, user: str) -> list:
    return [
        LLMMessage(role="system", content=system),
        LLMMessage(role="user", content=user),
    ]
