import json

import httpx
import pytest

from examples.fastapi.setup_agent import create_agent, main


ASSISTANT = '11111111-1111-4111-8111-111111111111'


def test_setup_creates_dedicated_agent_with_selected_model():
    requests = []

    def gateway(request):
        requests.append(request)
        return httpx.Response(201, json={'id': ASSISTANT})

    with httpx.Client(base_url='https://gateway.example', transport=httpx.MockTransport(gateway)) as client:
        assert create_agent(client, 'ollama/llama3.2:3b') == ASSISTANT

    assert len(requests) == 1
    assert requests[0].url.path == '/v1/assistants'
    payload = json.loads(requests[0].content)
    assert payload['model'] == 'ollama/llama3.2:3b'
    assert payload['name'] == 'Tutor di studio'
    assert payload['system_prompt']
    assert payload['memory'] == {'conversation': True, 'semantic': False}
    assert payload['limits']['max_tokens'] <= 4096
    assert payload['tools'] == []


@pytest.mark.parametrize('model', ['', '   '])
def test_setup_rejects_empty_model_before_gateway_call(model):
    def gateway(request):
        pytest.fail('No request expected for an empty model')

    with httpx.Client(base_url='https://gateway.example', transport=httpx.MockTransport(gateway)) as client:
        with pytest.raises(ValueError):
            create_agent(client, model)


@pytest.mark.parametrize('body', [{'id': 'not-a-uuid'}, {}, {'id': None}])
def test_setup_rejects_invalid_assistant_response(body):
    with httpx.Client(base_url='https://gateway.example', transport=httpx.MockTransport(
        lambda request: httpx.Response(201, json=body),
    )) as client:
        with pytest.raises(ValueError):
            create_agent(client, 'model')


def test_setup_cli_reports_missing_configuration_without_printing_secrets(monkeypatch, capsys):
    monkeypatch.delenv('UAI_MODEL', raising=False)
    monkeypatch.setenv('UAI_API_KEY', 'private-key')
    assert main() == 1
    output = capsys.readouterr()
    assert not output.out
    assert 'UAI_MODEL' in output.err
    assert 'private-key' not in output.err


@pytest.mark.parametrize('status', [201, 401, 500])
def test_setup_cli_only_prints_uuid_on_success(monkeypatch, capsys, status):
    from examples.fastapi import setup_agent

    real_client = httpx.Client

    def client(**kwargs):
        def gateway(request):
            assert request.headers['authorization'] == 'Bearer private-key'
            assert request.url == 'https://gateway.example/v1/assistants'
            return httpx.Response(status, json={'id': ASSISTANT, 'internal': 'private-key'})
        return real_client(**kwargs, transport=httpx.MockTransport(gateway))

    monkeypatch.setattr(setup_agent.httpx, 'Client', client)
    monkeypatch.setenv('UAI_MODEL', 'provider/model')
    monkeypatch.setenv('UAI_GATEWAY_URL', 'https://gateway.example')
    monkeypatch.setenv('UAI_API_KEY', 'private-key')
    assert main() == (0 if status == 201 else 1)
    output = capsys.readouterr()
    assert output.out == (ASSISTANT + '\n' if status == 201 else '')
    assert 'private-key' not in output.err
    if status != 201:
        assert str(status) in output.err
