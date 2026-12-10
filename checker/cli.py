"""Command-line interface for Grounded or Not."""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

from .service import check_answer_groq

def _read_text(value: str) -> str:
    path = Path(value)
    return path.read_text(encoding="utf-8") if path.is_file() else value

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check answer claims against a policy reference.")
    parser.add_argument("--reference", required=True, help="Reference text or path to a UTF-8 text file")
    parser.add_argument("--answer", required=True, help="Answer text or path to a UTF-8 text file")
    parser.add_argument("--required", action="append", default=[], help="Required fact to check (repeatable)")
    parser.add_argument("--mode", choices=("groq",), default="groq", help="LLM validation through Groq")
    parser.add_argument("--model", default=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"), help="Groq model name (Groq mode only)")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args(argv)
    try:
        reference = _read_text(args.reference)
        answer = _read_text(args.answer)
        result = check_answer_groq(reference, answer, required_facts=args.required, model=args.model)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(asdict(result), indent=2))
    else:
        # Windows terminals may use legacy encodings that cannot print every
        # Unicode character returned by the model.
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="replace")
        for item in result.claims:
            print(f"[{item.verdict}] {item.claim}")
            print(f"  Why: {item.reason}")
            for quote in item.evidence:
                print(f"  Evidence: {quote}")
        if result.missing_required_facts:
            print("\nMissing required facts:")
            for fact in result.missing_required_facts:
                print(f"  - {fact}")
        elif args.required:
            print("\nNo required facts flagged as missing.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
