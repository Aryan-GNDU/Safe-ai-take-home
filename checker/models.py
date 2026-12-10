from dataclasses import dataclass


@dataclass
class ClaimResult:
    claim: str
    verdict: str
    evidence: list[str]
    reason: str


@dataclass
class CheckResult:
    claims: list[ClaimResult]
    missing_required_facts: list[str]
