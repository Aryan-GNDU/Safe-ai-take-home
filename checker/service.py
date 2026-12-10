"""Groq-backed claim checking service."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .models import CheckResult, ClaimResult

try:
    from groq import Groq
except ImportError:  # Optional dependency used only in Groq mode.
    Groq = None

def check_answer_groq(reference: str, answer: str, *, required_facts: list[str] | None = None,
                      model: str = "openai/gpt-oss-20b", client=None) -> CheckResult:
    """Use Groq to assess each answer sentence against the supplied policy text.

    Requires GROQ_API_KEY in the environment or a project .env file and the
    optional Groq Python package. The model must quote evidence verbatim.
    """
    _load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Add it to .env; see .env.example.")
    if client is None:
        if Groq is None:
            raise ValueError("Groq mode needs the Groq client. Install requirements.txt first.")
        client = Groq(api_key=api_key)

    payload = {
        "answer": answer,
        "required_facts": required_facts or [],
        "reference": reference,
    }
    system_prompt = load_system_prompt()
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        temperature=0,
        max_tokens=2048,
        response_format={"type": "json_object"},
    )
    try:
        data = json.loads(response.choices[0].message.content)
    except (AttributeError, json.JSONDecodeError) as exc:
        raise ValueError("Groq returned unreadable JSON; retry the request or check the selected model.") from exc

    raw_claims = data.get("claims")
    if not isinstance(raw_claims, list):
        raise ValueError("Groq response did not contain a claims array.")
    allowed = {"supported", "partially_supported", "unsupported"}
    results = []
    for item in raw_claims:
        claim = item.get("claim", "")
        verdict = item.get("verdict")
        quotes = item.get("evidence", [])
        if isinstance(quotes, str):
            quotes = [quotes] if quotes else []
        if not isinstance(claim, str) or verdict not in allowed or not isinstance(quotes, list):
            raise ValueError("Groq returned an invalid claim, verdict, or evidence value.")
        if not all(isinstance(quote, str) for quote in quotes):
            raise ValueError("Groq evidence quotes must be strings.")
        valid_quotes = [quote for quote in quotes if quote and quote in reference]
        invalid_quotes = [quote for quote in quotes if quote and quote not in reference]
        reason = str(item.get("reason", ""))
        if invalid_quotes:
            reason += " Some proposed evidence was omitted because it was not an exact policy quote."
        results.append(ClaimResult(claim, verdict, valid_quotes, reason))
    missing = data.get("missing_required_facts", [])
    if not isinstance(missing, list) or not all(isinstance(fact, str) for fact in missing):
        raise ValueError("Groq returned an invalid missing-required-facts list.")
    return CheckResult(results, missing)


def load_system_prompt() -> str:
    """Load the versioned policy-checking prompt from its YAML config."""
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("Prompt loading needs PyYAML. Install requirements.txt first.") from exc

    prompt_path = Path(__file__).parent / "prompts" / "policy_claim_checker.yaml"
    config = yaml.safe_load(prompt_path.read_text(encoding="utf-8"))
    system_prompt = config.get("system") if isinstance(config, dict) else None
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError(f"Prompt config is missing a non-empty system field: {prompt_path}")
    return system_prompt


def _load_dotenv() -> None:
    """Read simple KEY=VALUE entries from .env without a third-party dependency."""
    env_path = Path(".env")
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip("\"").strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


