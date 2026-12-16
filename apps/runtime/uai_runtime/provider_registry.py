"""Host-owned provider adapter registry.

Adapters are selected by provider kind. The execution engine never imports a
concrete adapter, so registering one does not require changing strategy code.
Capabilities are declared per adapter and validated before a profile is applied.
"""
import os
import re
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from uai_core.providers import ModelProvider

from .provider import OpenAIProvider
from .providers import OllamaProvider

ProviderFactory = Callable[[str, str, int, httpx.AsyncBaseTransport | None], ModelProvider]
_KIND = re.compile(r'^[a-z][a-z0-9-]{0,31}$')
_ADAPTER_CAPABILITIES = frozenset({'chat', 'streaming', 'tool_calling', 'structured_output'})


class UnknownProviderKind(ValueError):
    pass


class UnsupportedProviderCapability(ValueError):
    pass


@dataclass(frozen=True)
class ProviderAdapter:
    kind: str
    capabilities: frozenset[str]
    build: ProviderFactory

    def __post_init__(self):
        if not _KIND.fullmatch(self.kind) or not self.capabilities <= _ADAPTER_CAPABILITIES:
            raise ValueError('invalid_provider_adapter')


class ProviderAdapterRegistry:
    def __init__(self):
        self._adapters: dict[str, ProviderAdapter] = {}

    def register(self, adapter: ProviderAdapter) -> None:
        if adapter.kind in self._adapters:
            raise ValueError('duplicate_provider_adapter')
        self._adapters[adapter.kind] = adapter

    def adapter(self, kind: str) -> ProviderAdapter:
        adapter = self._adapters.get(kind)
        if adapter is None:
            raise UnknownProviderKind('provider_kind_not_supported')
        return adapter

    def require(self, kind: str, capabilities) -> None:
        if not set(capabilities) <= self.adapter(kind).capabilities:
            raise UnsupportedProviderCapability('capability_not_supported')

    def create(self, kind: str, base_url: str, secret: str, max_tokens: int,
               transport: httpx.AsyncBaseTransport | None) -> ModelProvider:
        return self.adapter(kind).build(base_url, secret, max_tokens, transport)


def _openai(base_url: str, secret: str, max_tokens: int,
            transport: httpx.AsyncBaseTransport | None) -> ModelProvider:
    return OpenAIProvider(base_url, secret, transport=transport, max_tokens=max_tokens,
                          reasoning_effort=os.environ.get('MODEL_REASONING_EFFORT'))


def _ollama(base_url: str, _secret: str, max_tokens: int,
            transport: httpx.AsyncBaseTransport | None) -> ModelProvider:
    return OllamaProvider(base_url, transport=transport, max_tokens=max_tokens)


registry = ProviderAdapterRegistry()
registry.register(ProviderAdapter(
    kind='openai-compatible', build=_openai,
    capabilities=frozenset({'chat', 'streaming', 'tool_calling', 'structured_output'})))
registry.register(ProviderAdapter(
    kind='ollama', build=_ollama, capabilities=frozenset({'chat', 'streaming'})))

__all__ = ['ProviderAdapter', 'ProviderAdapterRegistry', 'UnknownProviderKind',
           'UnsupportedProviderCapability', 'registry']
