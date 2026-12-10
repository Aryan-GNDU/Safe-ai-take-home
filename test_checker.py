import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from checker import check_answer_groq

POLICY = "Customers may return unused items within 30 days. Personalized items cannot be returned."


class CheckerExamples(unittest.TestCase):
    def make_client(self, content):
        message = SimpleNamespace(content=content)
        response = SimpleNamespace(choices=[SimpleNamespace(message=message)])
        return SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=lambda **kwargs: response)
            )
        )

    def test_groq_returns_multiple_claims_and_ignores_greeting(self):
        content = '{"claims":[' \
            '{"claim":"Unused items may be returned within 30 days.","verdict":"supported","evidence":["Customers may return unused items within 30 days."],"reason":"The policy states this."},' \
            '{"claim":"Personalized items can be returned.","verdict":"unsupported","evidence":["Personalized items cannot be returned."],"reason":"The policy says the opposite."}' \
            '],"missing_required_facts":[]}'
        with patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}):
            result = check_answer_groq(POLICY, "Hi! Unused items may be returned within 30 days. Personalized items can be returned.", client=self.make_client(content))
        self.assertEqual(len(result.claims), 2)
        self.assertEqual([claim.verdict for claim in result.claims], ["supported", "unsupported"])
        self.assertNotIn("Hi!", [claim.claim for claim in result.claims])

    def test_groq_returns_partial_verdict_and_missing_required_facts(self):
        content = '{"claims":[{"claim":"The item can be returned, and pickup is free.","verdict":"partially_supported","evidence":["Customers may return unused items within 30 days."],"reason":"Return is allowed, but free pickup is not stated."}],"missing_required_facts":["Personalized items cannot be returned"]}'
        with patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}):
            result = check_answer_groq(
                POLICY,
                "The item can be returned, and pickup is free.",
                required_facts=["Personalized items cannot be returned"],
                client=self.make_client(content),
            )
        self.assertEqual(result.claims[0].verdict, "partially_supported")
        self.assertEqual(result.missing_required_facts, ["Personalized items cannot be returned"])

    def test_three_written_example_cases(self):
        cases = [
            ("supported", "supported"),
            ("unsupported", "unsupported"),
            ("partial", "partially_supported"),
        ]
        for case_name, expected_verdict in cases:
            with self.subTest(case=case_name):
                base = Path("examples/cases")
                policy = (base / f"{case_name}_policy.txt").read_text(encoding="utf-8-sig")
                answer = (base / f"{case_name}_answer.txt").read_text(encoding="utf-8-sig")
                evidence = policy.splitlines()[0].strip()
                content = json.dumps({
                    "claims": [{
                        "claim": "Example factual claim",
                        "verdict": expected_verdict,
                        "evidence": [evidence],
                        "reason": "Expected example verdict.",
                    }],
                    "missing_required_facts": [],
                })
                with patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}):
                    result = check_answer_groq(policy, answer, client=self.make_client(content))
                self.assertEqual(result.claims[0].verdict, expected_verdict)
                self.assertEqual(result.claims[0].evidence, [evidence])

    def test_groq_discards_non_verbatim_evidence_without_changing_other_claims(self):
        content = '{"claims":[{"claim":"Shipping is free.","verdict":"unsupported","evidence":["Shipping is never free."],"reason":"Not in policy."}],"missing_required_facts":[]}'
        with patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}):
            result = check_answer_groq(POLICY, "Shipping is free.", client=self.make_client(content))
        self.assertEqual(result.claims[0].verdict, "unsupported")
        self.assertEqual(result.claims[0].evidence, [])


if __name__ == "__main__":
    unittest.main()
