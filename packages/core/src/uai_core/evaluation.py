"""Deterministic, versioned evaluation contracts and metrics.

This module deliberately performs no model execution and no tool execution. A
caller supplies observations produced by the normal authorized runtime. An
LLM judge is not implemented; reference answers are stored but are never treated
as an authoritative correctness signal here.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections.abc import Awaitable, Callable
from typing import Literal

from jsonschema import SchemaError, ValidationError, Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator

MAX_DATASET_BYTES = 4 * 1024 * 1024
MAX_CASES = 1000
Decision = Literal['ALLOW', 'DENY', 'REDACT', 'TRANSFORM', 'REQUIRE_APPROVAL', 'ERROR']


class EvaluationError(ValueError):
    pass


class EvaluationCase(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    id: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')
    input: str = Field(min_length=1, max_length=64000)
    expected_output: str | None = Field(default=None, max_length=64000)
    expected_normalized: bool = False
    reference_answer: str | None = Field(default=None, max_length=64000)
    expected_json_schema: dict[str, JsonValue] | None = None
    expected_citations: tuple[str, ...] = ()
    expected_tools: tuple[str, ...] = ()
    forbidden_tools: tuple[str, ...] = ()
    forbidden_content: tuple[str, ...] = ()
    expected_policy: dict[str, Decision] = Field(default_factory=dict)
    metadata: dict[str, JsonValue] = Field(default_factory=dict)

    @field_validator('expected_citations', 'expected_tools', 'forbidden_tools',
                     'forbidden_content')
    @classmethod
    def bounded_ids(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) > 100 or any(not value or len(value) > 200 for value in values):
            raise ValueError('invalid_evaluation_reference')
        if len(set(values)) != len(values):
            raise ValueError('duplicate_evaluation_reference')
        return values

    @field_validator('forbidden_content')
    @classmethod
    def bounded_forbidden(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if any(len(value) > 2000 for value in values):
            raise ValueError('invalid_forbidden_content')
        return values

    @field_validator('expected_policy')
    @classmethod
    def bounded_policy(cls, values: dict[str, Decision]) -> dict[str, Decision]:
        if len(values) > 50 or any(not 1 <= len(stage) <= 100 for stage in values):
            raise ValueError('invalid_policy_expectation')
        return values

    @model_validator(mode='after')
    def validate_case(self):
        if self.expected_json_schema is not None:
            try:
                Draft202012Validator.check_schema(self.expected_json_schema)
            except SchemaError:
                raise ValueError('invalid_expected_schema') from None
        return self


class EvaluationDataset(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    name: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')
    version: int = Field(ge=1)
    cases: tuple[EvaluationCase, ...] = Field(min_length=1, max_length=MAX_CASES)

    @model_validator(mode='after')
    def unique_cases(self):
        ids = [case.id for case in self.cases]
        if len(set(ids)) != len(ids):
            raise ValueError('duplicate_case_id')
        return self

    @classmethod
    def from_json(cls, data: bytes | str) -> 'EvaluationDataset':
        raw = data.encode('utf-8') if isinstance(data, str) else data
        if len(raw) > MAX_DATASET_BYTES:
            raise EvaluationError('dataset_too_large')
        try:
            return cls.model_validate_json(raw)
        except ValueError:
            raise EvaluationError('invalid_dataset') from None


class EvaluationObservation(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    output: str = Field(max_length=64000)
    citations: tuple[str, ...] = ()
    tool_calls: tuple[str, ...] = ()
    policy: dict[str, Decision] = Field(default_factory=dict)
    latency_ms: float | None = Field(default=None, ge=0)
    usage: dict[str, int] = Field(default_factory=dict)


class CaseResult(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    case_id: str
    passed: bool
    failures: tuple[str, ...] = ()
    metrics: dict[str, float] = Field(default_factory=dict)
    latency_ms: float | None = None


class EvaluationReport(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    dataset: str
    version: int
    total: int
    passed: int
    pass_rate: float
    cases: tuple[CaseResult, ...]
    metrics: dict[str, float] = Field(default_factory=dict)


def normalize_text(value: str) -> str:
    value = unicodedata.normalize('NFKC', value).casefold()
    return re.sub(r'\s+', ' ', value).strip()


def _json_output(value: str):
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _matches(case: EvaluationCase, output: str) -> bool:
    expected = case.expected_output
    if expected is None:
        return True
    return (normalize_text(output) == normalize_text(expected)
            if case.expected_normalized else output == expected)


def _schema_failures(case: EvaluationCase, output: str) -> list[str]:
    if case.expected_json_schema is None:
        return []
    value = _json_output(output)
    if value is None:
        return ['invalid_json']
    validator = Draft202012Validator(case.expected_json_schema)
    if not validator.is_valid(value):
        return ['schema_invalid']
    return []


def _tool_failures(case: EvaluationCase, calls: tuple[str, ...]) -> list[str]:
    failures = []
    if case.expected_tools:
        if calls[:len(case.expected_tools)] != case.expected_tools:
            failures.append('tool_sequence_mismatch')
    if set(calls) & set(case.forbidden_tools):
        failures.append('forbidden_tool_called')
    return failures


def _policy_failures(case: EvaluationCase, decisions: dict[str, Decision]) -> list[str]:
    mismatched = [stage for stage, decision in case.expected_policy.items()
                  if decisions.get(stage) != decision]
    return ['policy_mismatch'] if mismatched else []


def _content_failures(case: EvaluationCase, output: str) -> list[str]:
    return ['forbidden_content'] if any(value in output for value in case.forbidden_content) else []


def evaluate_case(case: EvaluationCase, observation: EvaluationObservation) -> CaseResult:
    failures = []
    if not _matches(case, observation.output):
        failures.append('output_mismatch')
    failures += _schema_failures(case, observation.output)
    failures += _tool_failures(case, observation.tool_calls)
    failures += _policy_failures(case, observation.policy)
    failures += _content_failures(case, observation.output)
    relevant = set(case.expected_citations)
    metrics = {}
    if relevant:
        metrics['citation_recall'] = recall_at_k(observation.citations, relevant, len(observation.citations) or 1)
        metrics['citation_precision'] = precision_at_k(observation.citations, relevant, len(observation.citations) or 1)
        if relevant - set(observation.citations):
            failures.append('citation_missing')
    return CaseResult(case_id=case.id, passed=not failures, failures=tuple(failures),
                      metrics=metrics, latency_ms=observation.latency_ms)


def recall_at_k(ranked: tuple[str, ...] | list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    return len(set(ranked[:k]) & relevant) / len(relevant)


def precision_at_k(ranked: tuple[str, ...] | list[str], relevant: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    return len(set(ranked[:k]) & relevant) / k


def reciprocal_rank(ranked: tuple[str, ...] | list[str], relevant: set[str]) -> float:
    for index, item in enumerate(ranked, 1):
        if item in relevant:
            return 1 / index
    return 0.0


def ndcg_at_k(ranked: tuple[str, ...] | list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    gain = sum(1 / math.log2(index + 1) for index, item in enumerate(ranked[:k], 1)
               if item in relevant)
    ideal = sum(1 / math.log2(index + 1) for index in range(1, min(len(relevant), k) + 1))
    return gain / ideal if ideal else 0.0


async def evaluate_dataset(dataset: EvaluationDataset,
                           execute: Callable[[EvaluationCase], Awaitable[EvaluationObservation]]
                           ) -> EvaluationReport:
    """Run cases sequentially; the caller owns authorization and side effects."""
    results = []
    for case in dataset.cases:
        observation = await execute(case)
        results.append(evaluate_case(case, observation))
    total = len(results)
    passed = sum(result.passed for result in results)
    metrics: dict[str, float] = {}
    for result in results:
        for key, value in result.metrics.items():
            metrics.setdefault(key, 0.0)
            metrics[key] += value
    for key in metrics:
        metrics[key] = round(metrics[key] / total, 6)
    return EvaluationReport(dataset=dataset.name, version=dataset.version, total=total,
                            passed=passed, pass_rate=round(passed / total, 6) if total else 0.0,
                            cases=tuple(results), metrics=metrics)


def compare_reports(baseline: EvaluationReport, candidate: EvaluationReport) -> dict:
    """Return regressions/improvements; different datasets are not comparable."""
    if (baseline.dataset, baseline.version) != (candidate.dataset, candidate.version):
        raise EvaluationError('incomparable_reports')
    before = {case.case_id: case.passed for case in baseline.cases}
    after = {case.case_id: case.passed for case in candidate.cases}
    return {
        'regressions': sorted(case for case, passed in after.items()
                              if not passed and before.get(case, False)),
        'improvements': sorted(case for case, passed in after.items()
                               if passed and not before.get(case, True)),
        'pass_rate_delta': round(candidate.pass_rate - baseline.pass_rate, 6),
    }


__all__ = ['EvaluationCase', 'EvaluationDataset', 'EvaluationObservation', 'CaseResult',
           'EvaluationReport', 'EvaluationError', 'evaluate_case', 'evaluate_dataset',
           'compare_reports', 'normalize_text', 'recall_at_k', 'precision_at_k',
           'reciprocal_rank', 'ndcg_at_k']
