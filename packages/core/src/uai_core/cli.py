"""Minimal declarative assistant CLI. Server access uses the public /v1 API."""
from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from .declarative import (DeclarativeError, AssistantDocument, document_from_assistant,
                          dump_document, load_document)


def _read(path: str) -> AssistantDocument:
    return load_document(Path(path).read_bytes())


def _request(method: str, path: str, body: dict | None = None,
             etag: str | None = None) -> tuple[int, dict | list, dict]:
    base = os.environ.get('UAI_GATEWAY_URL', 'http://localhost:8080').rstrip('/')
    token = os.environ.get('UAI_API_TOKEN', '')
    if not token:
        raise DeclarativeError('UAI_API_TOKEN_required')
    headers = {'Authorization': f'Bearer {token}', 'Accept': 'application/json'}
    data = None
    if body is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(body).encode()
    if etag is not None:
        headers['If-Match'] = etag
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            payload = json.loads(raw) if raw else None
            return response.status, payload, dict(response.headers)
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            detail = json.loads(raw)
        except ValueError:
            detail = {'error': 'http_error'}
        raise DeclarativeError(f'gateway_{error.code}:{detail}') from None
    except urllib.error.URLError:
        raise DeclarativeError('gateway_unavailable') from None


def _remote(name: str) -> tuple[dict | None, dict]:
    _, assistants, _ = _request('GET', '/v1/assistants')
    if not isinstance(assistants, list):
        raise DeclarativeError('gateway_invalid_response')
    for assistant in assistants:
        if assistant.get('name') == name:
            return assistant, assistants
    return None, assistants


def _diff(local: AssistantDocument, remote: dict) -> str:
    left = json.dumps(local.to_assistant_payload(), indent=2,
                      ensure_ascii=False, sort_keys=True).splitlines()
    right = json.dumps(document_from_assistant(remote).to_assistant_payload(),
                       indent=2, ensure_ascii=False, sort_keys=True).splitlines()
    return '\n'.join(difflib.unified_diff(left, right, 'local', 'remote', lineterm=''))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='uai', description='Universal AI Kit declarative configuration')
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('validate', 'diff', 'apply'):
        command = commands.add_parser(name)
        command.add_argument('file')
    export = commands.add_parser('export')
    export.add_argument('name')
    commands.add_parser('schema')
    args = parser.parse_args(argv)
    try:
        if args.command == 'schema':
            print(json.dumps(AssistantDocument.model_json_schema(), indent=2, sort_keys=True))
            return 0
        if args.command == 'export':
            remote, _ = _remote(args.name)
            if remote is None:
                raise DeclarativeError('assistant_not_found')
            print(dump_document(document_from_assistant(remote)), end='')
            return 0
        document = _read(args.file)
        if args.command == 'validate':
            print(f'valid {document.metadata.name} {document.hash}')
            return 0
        remote, _ = _remote(document.metadata.name)
        if args.command == 'diff':
            print('new assistant' if remote is None else _diff(document, remote))
            return 0
        payload = document.to_assistant_payload()
        if remote is None:
            status, _, _ = _request('POST', '/v1/assistants', payload)
        else:
            if _diff(document, remote) == '':
                print(f'unchanged {document.metadata.name}')
                return 0
            status, _, _ = _request('PATCH', f"/v1/assistants/{remote['id']}", payload,
                                    etag=f'"{remote["version"]}"')
        print(f'applied {document.metadata.name} status={status}')
        return 0
    except DeclarativeError as error:
        print(f'error: {error.code}' if ':' in error.code else f'error: {error}',
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
