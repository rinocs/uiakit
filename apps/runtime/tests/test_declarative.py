import json

import pytest

from uai_core.declarative import (DeclarativeError, document_from_assistant,
                                  dump_document, load_document)

VALID = """\
apiVersion: uai/v2alpha1
kind: Assistant
metadata:
  name: support-assistant
  description: Customer support
spec:
  model:
    primary: default/support-model
  instructions:
    inline: You are a support assistant.
  tools:
    - products.search
  retrieval:
    knowledge_bases:
      - 4cbb1d64-6ac6-4f17-87ef-13d2c8cd5e2a
  security:
    output_mode: strict
  budgets:
    max_tokens: 16000
    timeout_seconds: 120
"""


def test_yaml_and_json_normalize_to_the_same_document():
    yaml_document = load_document(VALID)
    json_document = load_document(json.dumps(yaml_document.model_dump(mode='json')))
    assert yaml_document.hash == json_document.hash
    assert yaml_document.to_assistant_payload()['model'] == 'default/support-model'
    assert yaml_document.spec.security.output_mode.value == 'strict'


def test_duplicate_keys_and_aliases_are_rejected():
    with pytest.raises(DeclarativeError, match='duplicate_key'):
        load_document('a: 1\na: 2\n')
    with pytest.raises(DeclarativeError, match='aliases_not_supported'):
        load_document("apiVersion: &x uai/v2alpha1\nkind: Assistant\nmetadata: {name: a}\nspec: *x\n")


def test_unknown_fields_credentials_and_bad_strategy_are_rejected():
    with pytest.raises(DeclarativeError, match='invalid_document'):
        load_document(VALID + '  api_key: secret\n')
    with pytest.raises(DeclarativeError, match='chat strategy cannot declare tools'):
        load_document(VALID.replace('  model:', '  execution:\n    strategy: chat\n  model:'))
    with pytest.raises(DeclarativeError, match='tool-calling strategy requires tools'):
        load_document("""\
apiVersion: uai/v2alpha1
kind: Assistant
metadata: {name: empty}
spec:
  execution: {strategy: tool-calling}
  model: {primary: default/test}
""")


def test_document_size_and_unsafe_tags_are_rejected():
    with pytest.raises(DeclarativeError, match='document_too_large'):
        load_document('x' * (256 * 1024 + 1))
    with pytest.raises(DeclarativeError, match='invalid_yaml'):
        load_document('!!python/object/apply:os.system ["id"]')


def test_export_round_trip_strips_runtime_identity_but_not_configuration():
    assistant = {
        'id': '65f0ba6d-4f70-4fc3-b983-d45bb25f8183', 'version': 4,
        'name': 'support-assistant', 'description': 'Customer support',
        'model': 'default/support-model', 'system_prompt': 'You are a support assistant.',
        'tools': ['products.search'], 'knowledge_base_ids': ['4cbb1d64-6ac6-4f17-87ef-13d2c8cd5e2a'],
        'memory': {'conversation': True, 'semantic': False},
        'limits': {'max_input_chars': 64000, 'max_output_chars': 64000,
                   'duration_seconds': 120, 'max_steps': 4, 'max_tool_calls': 8,
                   'max_tokens': 16000},
        'policy': {'require_tool_approval': True}, 'output_mode': 'strict',
    }
    document = document_from_assistant(assistant)
    assert document.to_assistant_payload() == {
        key: value for key, value in assistant.items() if key not in ('id', 'version')
    }
    assert 'id:' not in dump_document(document)


def test_cli_validates_without_server_access(tmp_path):
    import subprocess
    import sys
    path = tmp_path / 'assistant.yaml'
    path.write_text(VALID)
    result = subprocess.run([sys.executable, '-m', 'uai_core.cli', 'validate', str(path)],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith('valid support-assistant ')
