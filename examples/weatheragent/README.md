# Weather agent example

This example installs a trusted Python plugin, activates it through the public
API and gives one assistant access to its read-only forecast tool. The forecast
is simulated, so the tool itself needs no external API or credentials.

## Run from the repository root

Configure the local `.env` as described in the [installation guide](../../docs/installation.md).
Use an OpenAI-compatible provider with a model that supports function calling
and accepts UAI’s namespaced tool IDs. Use the model ID shown by `GET /v1/models`,
including its provider prefix if configured. The Compose override declares tool
calling for the bootstrap model. For an existing provider profile, enable that
capability for the chosen model in the console.

```bash
docker compose build runtime
docker compose -f compose.yaml -f examples/weatheragent/compose.yaml up -d --build --wait postgres runtime gateway

export UAI_BASE_URL=http://127.0.0.1:8080
export UAI_MODEL='your-model-id'
# Set UAI_API_KEY to the local bootstrap admin key before running the demo.
bash examples/weatheragent/run.sh
```

The script requires `curl`, `jq` and a credential with `plugins:read`,
`plugins:write`, `assistants:write`, `conversations:write`, `messages:write`,
`tools:execute` and `audit:read`. The stream must end with `response.completed`,
and the audit log must contain `tool_execution.completed` for the forecast tool.
Each invocation creates an assistant and a conversation in the selected installation.

## Use the same pattern for your own plugin

1. Define the package and its manifest. The [weather plugin](../../plugins/examples/weatheragent/src/uai_plugin_weatheragent/__init__.py)
   declares the ID `org.uai.weatheragent`, the `tools` capability and a Pydantic
   config model. Its tool has a matching ID prefix, typed input and output, an
   async handler, a risk level and `tools:execute` permission. Both data models
   forbid extra fields and supply the JSON schemas declared on the tool.
2. Install the package in the runtime image. The [Dockerfile](Dockerfile) adds the
   package to the stock image and returns to the runtime’s unprivileged user.
3. Give the runtime an explicit list of trusted plugin instances. The
   [runtime entry point](runtime.py) pairs `WeatherPlugin()` with `WeatherConfig`.
4. Activate the installed plugin and select its tool for the assistant. The
   [assistant payload](assistant.json) sets a prompt, one tool and execution limits.
   The [script](run.sh) uses the plugins ETag for activation, creates the assistant
   and conversation, sends a message and checks the audit event.

Disable **Weather demo** in the Plugins page before switching back to the stock
runtime image. The desired activation state is persisted by the gateway.

For a plugin that changes the prompt, see [Hello](../../plugins/examples/hello/src/uai_plugin_hello/__init__.py).
For an extension running outside the runtime process, see the
[isolated HTTP example](../../plugins/examples/isolated-http/server.py) and the
[example index](../../docs/examples.md#isolated-http-plugin).
