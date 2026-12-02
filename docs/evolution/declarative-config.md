# Declarative assistant configuration

`uai/v2alpha1` assistant documents are portable, versioned configuration. The
schema is derived from fields the gateway and runtime already implement; unknown
fields are rejected.

```yaml
apiVersion: uai/v2alpha1
kind: Assistant

metadata:
  name: support-assistant
  description: Customer support

spec:
  model:
    primary: default/support-model

  instructions:
    inline: >
      You are a customer support assistant.

  tools:
    - products.search

  retrieval:
    knowledge_bases:
      - 4cbb1d64-6ac6-4f17-87ef-13d2c8cd5e2a

  memory:
    conversation: true
    semantic: false

  security:
    output_mode: strict

  budgets:
    max_steps: 8
    max_tokens: 16000
    timeout_seconds: 120
```

`execution.strategy` may be `chat` or `tool-calling`. If present it must match
the declared tools: `chat` cannot declare tools and `tool-calling` requires at
least one. If omitted, the gateway/runtime continue to infer the strategy from
the tool list.

## CLI

```bash
uai validate assistant.yaml
uai diff assistant.yaml
uai apply assistant.yaml
uai export support-assistant
uai schema
```

`apply` and `export` call the public gateway API:

```bash
export UAI_GATEWAY_URL=http://localhost:8080
export UAI_API_TOKEN=...
```

`apply` creates a missing assistant or patches an existing one using its current
`ETag` for optimistic concurrency. An unchanged normalized document is reported
as `unchanged`. `diff` compares the normalized assistant payload, not formatting.

## Security and limits

- YAML is parsed as data with `SafeLoader`; Python tags, aliases, duplicate keys,
  remote includes and object construction are rejected.
- Documents are limited to 256 KiB, 5,000 nodes and depth 20.
- Configuration contains references only; credentials in a document are
  rejected as unknown fields.
- The schema intentionally excludes directives, skills and execution strategies
  the runtime does not implement.
- Local validation cannot prove referenced models, tools or knowledge bases
  exist; `apply` relies on the gateway's authoritative checks.
- YAML and JSON inputs normalize to the same canonical document and hash.
