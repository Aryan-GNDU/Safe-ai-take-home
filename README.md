# Grounded or Not

A small Python command-line checker that uses Groq to evaluate answer claims against a policy reference. It is organized as `checker/models.py` for result types, `checker/service.py` for checking logic, and `checker/cli.py` for terminal input and output. It reports `supported`, `partially_supported`, or `unsupported`, includes exact policy evidence, and can flag required facts that seem absent.

## Run it

Requires Python 3.10 or newer, the Groq Python client, and a Groq API key in `.env`.

```powershell
python -m checker --reference examples/policy.txt --answer examples/answer.txt --required "Personalized items cannot be returned"
```

You can pass text directly instead of file paths:

```powershell
python -m checker --reference "Returns allowed within 30 days." --answer "Returns are allowed within 30 days." --json
```

The sample files contain a multi-section returns policy and a realistic support reply with supported, unsupported, and conflicting claims. Add the checks you want to run with repeatable `--required` flags.

Run the tests with `python -m unittest discover -v`. Tests mock the API and do not make billable requests.

## Groq setup

1. Install the client: `python -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and set `GROQ_API_KEY` to your Groq API key. Never commit `.env`; it is ignored by Git.
3. Run: `python -m checker --reference examples/policy.txt --answer examples/answer.txt --required "Personalized items cannot be returned"`.

Groq receives the complete supplied policy and answer and identifies factual claims before returning a verdict for each. The checker requires exact policy quotations and discards any evidence quote that does not appear verbatim in the reference. This makes citations auditable, but does not guarantee the model's conclusion is correct. API access may require credits; confirm current account pricing before use. Set `GROQ_MODEL` in `.env` or pass `--model` to choose a model.

## Three example cases

Each case has its own policy and answer under `examples/cases/`:

- **Supported:** `supported_policy.txt` and `supported_answer.txt`
- **Unsupported:** `unsupported_policy.txt` and `unsupported_answer.txt` (includes a free overnight shipping claim absent from policy)
- **Partially supported:** `partial_policy.txt` and `partial_answer.txt` (return/refund details are supported, but free return shipping conflicts with the policy)

Run any case, for example:

```powershell
python -m checker --reference examples/cases/partial_policy.txt --answer examples/cases/partial_answer.txt
```

The tests load all three written pairs and feed controlled Groq-shaped responses into the parser. This checks our handling of expected verdicts deterministically; it does not call Groq or verify the model's judgment. The earlier `examples/policy.txt` and `examples/answer.txt` remain a longer mixed-claims scenario.

## Where it can be wrong

Groq can reason about paraphrases and context, but can still make mistakes; exact-quote validation verifies only that evidence exists, not that it logically supports the claim. Sentence splitting is intentionally simple. Treat verdicts as review cues and check evidence before using them for customer decisions. With more time, I would build a larger hand-labeled evaluation set and measure each mode's errors.
