# Deterministic evaluation library

## Purpose

`packages/core/src/uai_core/evaluation.py` provides versioned dataset
contracts and deterministic scoring for assistant comparisons. It is a library
boundary, not a hosted evaluation service. It executes no model, tool or HTTP
request and performs no persistence.

## Dataset contract

```json
{
  "name": "support",
  "version": 1,
  "cases": [
    {
      "id": "refund-policy",
      "input": "Can I get a refund?",
      "expected_output": "Refunds are available within 30 days.",
      "expected_normalized": true,
      "expected_citations": ["policy/refunds"],
      "expected_tools": ["policy.search"],
      "forbidden_tools": ["payments.refund"],
      "forbidden_content": ["internal-only"],
      "expected_policy": {"output.before_publish": "ALLOW"},
      "expected_json_schema": {"type": "object", "required": ["answer"]}
    }
  ]
}
```

Unknown fields, duplicate case IDs, duplicate references, invalid JSON Schemas,
more than 1,000 cases and documents over 4 MiB are rejected. `input` and outputs
are bounded to 64,000 characters. Dataset files are untrusted input; the loader
never constructs objects from YAML tags or executes content.

## Checks

- Exact or NFKC/casefold/whitespace-normalized output equality.
- Draft 2020-12 JSON Schema validation of parsed JSON output.
- Expected tool-call prefix and forbidden tool calls.
- Exact policy decision per configured stage.
- Forbidden content substrings.
- Citation presence, recall and precision.
- Recall@K, precision@K, reciprocal rank and nDCG helpers for retrieval cases.

A case fails if any check fails. A reference answer is stored for future
model-assisted evaluation but is not scored deterministically and is not
authoritative.

## Runner and comparison

```python
import asyncio
from uai_core.evaluation import EvaluationDataset, evaluate_dataset, compare_reports

dataset = EvaluationDataset.from_json(open('dataset.json', 'rb').read())

async def execute(case):
    # Call the normal authorized runtime; never execute mutating tools here.
    return await collect_observation(case)

baseline = asyncio.run(evaluate_dataset(dataset, execute))
candidate = asyncio.run(evaluate_dataset(dataset, execute_candidate))
print(compare_reports(baseline, candidate))
```

The caller owns authorization, provider selection, timeouts and observation
capture. The runner is sequential by default so a dataset cannot accidentally
multiply provider concurrency.

## Deliberately not implemented

- No evaluation API, database tables, retention or project isolation. Do not
  send private datasets through a shared deployment until project isolation
  exists.
- No background evaluation jobs.
- No LLM-as-judge. A future judge must version its model, prompt, rubric and
  thresholds and is never an authoritative oracle.
- No execution of real tools. Evaluation observations may describe tool calls;
  the library never invokes them.
- No cost estimation. Usage is captured raw; pricing is not assumed.

These omissions are why the roadmap marks P2-01 **PARTIAL**, not verified.
