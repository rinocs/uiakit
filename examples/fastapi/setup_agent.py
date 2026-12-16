"""Create the example's agent: python -m examples.fastapi.setup_agent."""
import os
import sys
from uuid import UUID

import httpx


def create_agent(client: httpx.Client, model: str) -> str:
    if not model.strip():
        raise ValueError('UAI_MODEL must be nonempty')
    response = client.post('/v1/assistants', json={
        'name': 'Tutor di studio',
        'description': 'Un tutor personale che spiega, propone esercizi e verifica la comprensione.',
        'model': model,
        'system_prompt': (
            'Sei il tutor di studio personale di questa applicazione. Rispondi in italiano. '
            'Aiuta a capire un argomento, preparare una verifica o fare pratica. '
            'Se mancano argomento o livello, chiedili prima di proporre un percorso. '
            'Spiega un concetto alla volta con un esempio concreto, poi proponi una breve '
            'domanda per verificare la comprensione. Quando lo studente prova a rispondere, '
            'offri un suggerimento prima della soluzione completa. '
            'Se il messaggio include un esercizio selezionato, usalo per interpretare '
            'richieste come «mi dai un indizio?». '
            'Ricorda obiettivi e livello emersi nella conversazione. '
            'Distingui fatti e ipotesi; se non sai qualcosa, dillo. '
            'Non affermare di avere accesso a documenti, internet o strumenti esterni.'
        ),
        'memory': {'conversation': True, 'semantic': False},
        'tools': [],
        'limits': {
            'max_input_chars': 8000, 'max_output_chars': 8000,
            'duration_seconds': 120, 'max_steps': 4,
            'max_tool_calls': 0, 'max_tokens': 2048,
        },
        'policy': {'require_tool_approval': True},
    }, follow_redirects=False)
    response.raise_for_status()
    try:
        return str(UUID(response.json()['id']))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ValueError('Gateway returned an invalid assistant ID') from None


def main() -> int:
    for name in ('UAI_MODEL', 'UAI_GATEWAY_URL', 'UAI_API_KEY'):
        if not os.environ.get(name, '').strip():
            print(f'Set {name} before creating the agent.', file=sys.stderr)
            return 1
    try:
        with httpx.Client(
            base_url=os.environ['UAI_GATEWAY_URL'],
            headers={'Authorization': f"Bearer {os.environ['UAI_API_KEY']}"},
            timeout=30,
        ) as client:
            assistant_id = create_agent(client, os.environ['UAI_MODEL'])
    except httpx.HTTPStatusError as error:
        print(f'Agent creation failed (HTTP {error.response.status_code}). Check gateway permissions and UAI_MODEL.', file=sys.stderr)
        return 1
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        print('Agent creation failed. Check the gateway URL, connection and response.', file=sys.stderr)
        return 1
    print(assistant_id)
    return 0


if __name__ == '__main__':
    sys.exit(main())
