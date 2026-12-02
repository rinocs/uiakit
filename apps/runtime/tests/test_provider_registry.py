import pytest

from uai_core.providers import ModelChunk
from uai_runtime.provider_registry import (ProviderAdapter, ProviderAdapterRegistry,
                                            UnknownProviderKind,
                                            UnsupportedProviderCapability)


class Adapter:
    async def stream(self, request):
        yield ModelChunk(text='custom')


def test_adapter_registration_is_explicit_and_extensible():
    registry = ProviderAdapterRegistry()
    registry.register(ProviderAdapter(
        kind='custom', capabilities=frozenset({'chat', 'streaming'}),
        build=lambda base, secret, tokens, transport: Adapter()))
    provider = registry.create('custom', 'http://provider/v1', '', 128, None)
    assert isinstance(provider, Adapter)
    registry.require('custom', {'chat', 'streaming'})
    with pytest.raises(UnsupportedProviderCapability):
        registry.require('custom', {'tool_calling'})
    with pytest.raises(UnknownProviderKind):
        registry.create('missing', 'http://provider/v1', '', 128, None)


def test_duplicate_and_invalid_adapters_are_rejected():
    registry = ProviderAdapterRegistry()
    adapter = ProviderAdapter(kind='custom', capabilities=frozenset(),
                              build=lambda *args: Adapter())
    registry.register(adapter)
    with pytest.raises(ValueError, match='duplicate_provider_adapter'):
        registry.register(adapter)
    with pytest.raises(ValueError, match='invalid_provider_adapter'):
        ProviderAdapter(kind='Bad Kind', capabilities=frozenset(), build=lambda *args: Adapter())


def test_builtin_adapters_declare_only_supported_capabilities(monkeypatch):
    from uai_runtime.provider_control import ProviderConfig, make_active
    monkeypatch.setenv('MODEL_API_KEY', 'secret')
    with pytest.raises(ValueError, match='capability_not_supported'):
        ProviderConfig.model_validate({
            'revision': 1, 'provider': 'ollama', 'base_url': 'http://ollama:11434',
            'api_key_ref': '', 'max_output_tokens': 128,
            'models': [{'id': 'qwen', 'capabilities': ['tool_calling']}],
        })
    config = ProviderConfig.model_validate({
        'revision': 1, 'provider': 'openai-compatible', 'base_url': 'http://provider/v1',
        'api_key_ref': 'MODEL_API_KEY', 'max_output_tokens': 128,
        'models': [{'id': 'test', 'capabilities': ['tool_calling']}],
    })
    active = make_active(config, None)
    assert active.resolve('test').definition.capabilities >= {'tool_calling'}
