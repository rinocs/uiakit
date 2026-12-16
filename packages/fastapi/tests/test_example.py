from functools import partial
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from examples.fastapi import app as example_app
from examples.fastapi.setup_agent import create_agent, main


ASSISTANT = '11111111-1111-4111-8111-111111111111'
DEMO_LOGIN = ('student', 'test-password')


@pytest.fixture
def practice_app(monkeypatch):
    variables = {
        'WIDGET_DEMO_USERNAME': DEMO_LOGIN[0],
        'WIDGET_DEMO_PASSWORD': DEMO_LOGIN[1],
        'WIDGET_ORIGIN': 'http://localhost:8000',
        'UAI_GATEWAY_URL': 'http://gateway.example',
        'UAI_PUBLIC_GATEWAY_URL': 'http://gateway.example',
        'UAI_API_KEY': 'test-gateway-key',
        'UAI_ASSISTANT_ID': ASSISTANT,
    }
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    # The practice API can be tested before the browser assets are built.
    monkeypatch.setattr(example_app, 'StaticFiles', partial(example_app.StaticFiles, check_dir=False))
    with TestClient(example_app.create_app()) as client:
        yield client


def test_exercises_and_practice_page_require_login(practice_app):
    assert practice_app.get('/').status_code == 401
    assert practice_app.get('/api/exercises').status_code == 401
    assert practice_app.post('/api/exercises/somma/check', json={'answer': '5/6'}).status_code == 401

    page = practice_app.get('/', auth=DEMO_LOGIN)
    assert page.status_code == 200
    assert 'Laboratorio di frazioni' in page.text
    assert '<uai-chat' in page.text
    assert 'test-gateway-key' not in page.text
    exercises = practice_app.get('/api/exercises', auth=DEMO_LOGIN).json()
    assert {'id': 'somma', 'title': 'Somma', 'prompt': 'Quanto fa 1/2 + 1/3?'} in exercises
    assert all(exercise.keys() == {'id', 'title', 'prompt'} for exercise in exercises)


@pytest.mark.parametrize(('exercise', 'answer', 'status', 'correct'), [
    ('somma', ' 10 / 12 ', 200, True),
    ('differenza', '1/3', 200, False),
    ('prodotto', '-1/-2', 200, True),
    ('prodotto', '1', 200, False),
    ('somma', '5/0', 422, None),
    ('somma', '1/2 + 1/3', 422, None),
    ('unknown', '5/6', 404, None),
])
def test_check_answer(practice_app, exercise, answer, status, correct):
    response = practice_app.post(f'/api/exercises/{exercise}/check', json={'answer': answer}, auth=DEMO_LOGIN)
    assert response.status_code == status
    if status == 200:
        assert response.json() == {'correct': correct}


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
