"""Versioned, safe declarative assistant configuration.

YAML is parsed as data only: no tags, aliases, includes or object construction.
The schema intentionally covers capabilities the runtime already implements.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Annotated, Literal
from uuid import UUID, uuid4

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .configuration import AssistantConfig, ExecutionLimits, MemoryConfig
from .output import OutputMode

MAX_DOCUMENT_BYTES = 256 * 1024
MAX_NODES = 5000
MAX_DEPTH = 20
API_VERSION = 'uai/v2alpha1'
ToolName = Annotated[str, Field(pattern=r'^[a-z][a-z0-9_.-]{0,99}$')]


class DeclarativeError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class Metadata(_Strict):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default='', max_length=4000)

    @model_validator(mode='after')
    def trimmed(self):
        if self.name != self.name.strip():
            raise ValueError('metadata.name must not have surrounding whitespace')
        return self


class Execution(_Strict):
    strategy: Literal['chat', 'tool-calling'] | None = None
    max_steps: int | None = Field(default=None, ge=0, le=16)


class Model(_Strict):
    primary: str = Field(min_length=1, max_length=200)


class Instructions(_Strict):
    inline: str = Field(default='', max_length=16000)


class Retrieval(_Strict):
    knowledge_bases: tuple[UUID, ...] = ()


class Memory(_Strict):
    conversation: bool = True
    semantic: bool = False


class Security(_Strict):
    output_mode: OutputMode = OutputMode.DIRECT


class Budgets(_Strict):
    max_input_chars: int | None = Field(default=None, gt=0)
    max_output_chars: int | None = Field(default=None, gt=0)
    max_tokens: int | None = Field(default=None, ge=0, le=1_000_000)
    timeout_seconds: float | None = Field(default=None, gt=0)
    max_tool_calls: int | None = Field(default=None, ge=0, le=32)


class Spec(_Strict):
    execution: Execution = Execution()
    model: Model
    instructions: Instructions = Instructions()
    tools: tuple[ToolName, ...] = ()
    retrieval: Retrieval = Retrieval()
    memory: Memory = Memory()
    security: Security = Security()
    budgets: Budgets = Budgets()
    structured_output: dict | None = None

    @model_validator(mode='after')
    def strategy_matches_tools(self):
        if len(set(self.tools)) != len(self.tools):
            raise ValueError('duplicate tool')
        if self.execution.strategy == 'chat' and self.tools:
            raise ValueError('chat strategy cannot declare tools')
        if self.execution.strategy == 'tool-calling' and not self.tools:
            raise ValueError('tool-calling strategy requires tools')
        return self


class AssistantDocument(_Strict):
    apiVersion: Literal['uai/v2alpha1']
    kind: Literal['Assistant']
    metadata: Metadata
    spec: Spec

    @property
    def hash(self) -> str:
        return hashlib.sha256(self.canonical_json().encode()).hexdigest()

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode='json', exclude_none=True),
                          sort_keys=True, separators=(',', ':'), ensure_ascii=False)

    def to_assistant(self, *, id: UUID, version: int) -> AssistantConfig:
        limits = ExecutionLimits().model_dump()
        for key in ('max_input_chars', 'max_output_chars', 'max_tokens',
                    'max_tool_calls'):
            value = getattr(self.spec.budgets, key)
            if value is not None:
                limits[key] = value
        if self.spec.budgets.timeout_seconds is not None:
            limits['duration_seconds'] = self.spec.budgets.timeout_seconds
        if self.spec.execution.max_steps is not None:
            limits['max_steps'] = self.spec.execution.max_steps
        return AssistantConfig(
            id=id, version=version, name=self.metadata.name,
            description=self.metadata.description, model=self.spec.model.primary,
            system_prompt=self.spec.instructions.inline, tools=self.spec.tools,
            knowledge_base_ids=self.spec.retrieval.knowledge_bases,
            memory=MemoryConfig(conversation=self.spec.memory.conversation,
                                semantic=self.spec.memory.semantic),
            limits=ExecutionLimits(**limits), output_mode=self.spec.security.output_mode,
            structured_output=self.spec.structured_output)

    def to_assistant_payload(self) -> dict:
        """The same normalized fields accepted by POST/PATCH /v1/assistants."""
        return self.to_assistant(id=uuid4(), version=1).model_dump(
            mode='json', exclude={'id', 'version', 'directives', 'skills'}, exclude_none=True)


def _validate_nodes(node, seen: set[int], depth: int = 0) -> None:
    if depth > MAX_DEPTH or len(seen) > MAX_NODES:
        raise DeclarativeError('document_too_complex')
    if id(node) in seen:
        raise DeclarativeError('aliases_not_supported')
    seen.add(id(node))
    if isinstance(node, yaml.MappingNode):
        for key, value in node.value:
            if not isinstance(key, yaml.ScalarNode):
                raise DeclarativeError('non_scalar_key')
            _validate_nodes(key, seen, depth + 1)
            _validate_nodes(value, seen, depth + 1)
    elif isinstance(node, yaml.SequenceNode):
        for value in node.value:
            _validate_nodes(value, seen, depth + 1)


def _unique_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError:
            raise DeclarativeError('non_scalar_key') from None
        if duplicate:
            raise DeclarativeError('duplicate_key')
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


class _SafeLoader(yaml.SafeLoader):
    pass


_SafeLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def load_document(text: str | bytes) -> AssistantDocument:
    if isinstance(text, str):
        text = text.encode('utf-8')
    if len(text) > MAX_DOCUMENT_BYTES:
        raise DeclarativeError('document_too_large')
    try:
        node = yaml.compose(text, Loader=_SafeLoader)
    except yaml.YAMLError:
        raise DeclarativeError('invalid_yaml') from None
    if node is None:
        raise DeclarativeError('invalid_document')
    _validate_nodes(node, set())
    try:
        data = yaml.load(text, Loader=_SafeLoader)
    except yaml.YAMLError:
        raise DeclarativeError('invalid_yaml') from None
    if not isinstance(data, dict):
        raise DeclarativeError('invalid_document')
    try:
        document = AssistantDocument.model_validate(data)
        # Reuse the authoritative assistant validator (schema, limits, features).
        document.to_assistant(id=uuid4(), version=1)
    except ValidationError as error:
        details = '; '.join(
            f"{'.'.join(str(part) for part in item['loc']) or '<root>'}: {item['msg']}"
            for item in error.errors()[:10])
        raise DeclarativeError(f'invalid_document: {details}') from None
    except ValueError as error:
        raise DeclarativeError(f'invalid_document: {error}') from None
    return document


def document_from_assistant(data: dict) -> AssistantDocument:
    """Convert an API assistant record into its portable declarative form."""
    tools = data.get('tools') or []
    limits = data.get('limits') or {}
    memory = data.get('memory') or {}
    return AssistantDocument.model_validate({
        'apiVersion': API_VERSION,
        'kind': 'Assistant',
        'metadata': {'name': data.get('name', ''),
                     'description': data.get('description', '')},
        'spec': {
            'execution': {'strategy': 'tool-calling' if tools else 'chat',
                          'max_steps': limits.get('max_steps')},
            'model': {'primary': data.get('model', '')},
            'instructions': {'inline': data.get('system_prompt', '')},
            'tools': tools,
            'retrieval': {'knowledge_bases': data.get('knowledge_base_ids') or []},
            'memory': {'conversation': memory.get('conversation', True),
                       'semantic': memory.get('semantic', False)},
            'security': {'output_mode': data.get('output_mode') or 'direct'},
            'budgets': {key: limits.get(key) for key in (
                'max_input_chars', 'max_output_chars', 'max_tokens', 'max_tool_calls')}
                       | {'timeout_seconds': limits.get('duration_seconds')},
            'structured_output': data.get('structured_output'),
        },
    })


def dump_document(document: AssistantDocument) -> str:
    return yaml.safe_dump(document.model_dump(mode='json', exclude_none=True),
                          sort_keys=False, allow_unicode=True)
