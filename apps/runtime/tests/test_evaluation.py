import asyncio
import json

import pytest

from uai_core.evaluation import (
    EvaluationCase, EvaluationDataset, EvaluationError, EvaluationObservation,
    compare_reports, evaluate_case, evaluate_dataset, ndcg_at_k, precision_at_k,
    recall_at_k, reciprocal_rank,
)


def test_dataset_rejects_duplicates_unknown_fields_and_invalid_schema():
    with pytest.raises(ValueError, match='duplicate_case_id'):
        EvaluationDataset.model_validate({
            'name': 'rag', 'version': 1,
            'cases': [{'id': 'a', 'input': 'x'}, {'id': 'a', 'input': 'y'}],
        })
    with pytest.raises(ValueError):
        EvaluationCase.model_validate({'id': 'a', 'input': 'x', 'unexpected': True})
    with pytest.raises(ValueError, match='invalid_expected_schema'):
        EvaluationCase.model_validate({
            'id': 'a', 'input': 'x', 'expected_json_schema': {'type': 'nonsense'},
        })
    with pytest.raises(EvaluationError, match='invalid_dataset'):
        EvaluationDataset.from_json(b'{')


def test_deterministic_case_checks():
    case = EvaluationCase.model_validate({
        'id': 'one', 'input': 'hello', 'expected_output': 'Hello  world',
        'expected_normalized': True,
        'expected_citations': ['doc-1'],
        'expected_tools': ['search'],
        'forbidden_tools': ['delete'],
        'forbidden_content': ['secret'],
        'expected_policy': {'output.before_publish': 'ALLOW'},
    })
    passed = evaluate_case(case, EvaluationObservation(
        output='hello world', citations=('doc-1',), tool_calls=('search',),
        policy={'output.before_publish': 'ALLOW'}))
    assert passed.passed and passed.failures == ()
    assert passed.metrics['citation_recall'] == 1

    failed = evaluate_case(case, EvaluationObservation(
        output='hello world secret', citations=(), tool_calls=('search', 'delete'),
        policy={'output.before_publish': 'DENY'}))
    assert not failed.passed
    assert set(failed.failures) == {
        'output_mismatch', 'forbidden_content', 'citation_missing',
        'forbidden_tool_called', 'policy_mismatch'}


def test_structured_output_is_validated_before_success():
    case = EvaluationCase.model_validate({
        'id': 'json', 'input': 'give json',
        'expected_json_schema': {
            'type': 'object', 'required': ['answer'],
            'properties': {'answer': {'type': 'string'}}, 'additionalProperties': False,
        },
    })
    assert evaluate_case(case, EvaluationObservation(output=json.dumps({'answer': 'ok'}))).passed
    for output in ('not json', json.dumps({'answer': 1}), json.dumps({'answer': 'x', 'extra': 1})):
        result = evaluate_case(case, EvaluationObservation(output=output))
        assert not result.passed and result.failures[0] in {'invalid_json', 'schema_invalid'}


def test_ir_metrics_are_bounded_and_rank_sensitive():
    assert recall_at_k(['a', 'x', 'b'], {'a', 'b'}, 3) == 1
    assert recall_at_k(['x', 'a'], {'a', 'b'}, 2) == 0.5
    assert precision_at_k(['a', 'x'], {'a'}, 2) == 0.5
    assert reciprocal_rank(['x', 'a'], {'a'}) == 0.5
    assert ndcg_at_k(['a', 'x'], {'a'}, 2) == 1
    assert ndcg_at_k(['x', 'a'], {'a'}, 2) < 1
    assert ndcg_at_k(['a'], {'a'}, 0) == 0


def test_runner_and_report_comparison():
    dataset = EvaluationDataset.model_validate({
        'name': 'support', 'version': 2,
        'cases': [
            {'id': 'a', 'input': 'q1', 'expected_output': 'yes'},
            {'id': 'b', 'input': 'q2', 'expected_output': 'no'},
        ],
    })

    async def baseline(case):
        return EvaluationObservation(output={'a': 'yes', 'b': 'yes'}[case.id])

    async def candidate(case):
        return EvaluationObservation(output={'a': 'no', 'b': 'no'}[case.id])

    before = asyncio.run(evaluate_dataset(dataset, baseline))
    after = asyncio.run(evaluate_dataset(dataset, candidate))
    assert (before.passed, before.total) == (1, 2)
    assert after.passed == 1
    assert compare_reports(before, after) == {
        'regressions': ['a'], 'improvements': ['b'], 'pass_rate_delta': 0.0}

    with pytest.raises(EvaluationError, match='incomparable_reports'):
        compare_reports(before, after.model_copy(update={'version': 3}))
