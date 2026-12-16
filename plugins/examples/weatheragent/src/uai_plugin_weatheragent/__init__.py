"""A trusted example plugin that returns a simulated forecast."""
from pydantic import BaseModel, ConfigDict, Field

from uai_core.tools import ToolDefinition
from uai_plugin_sdk.manifest import PluginManifest
from uai_plugin_sdk.plugin import Plugin, PluginHealth, PluginRegistrar

PLUGIN_ID = 'org.uai.weatheragent'
TOOL_ID = f'{PLUGIN_ID}.weather'


class WeatherConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')


class WeatherInput(BaseModel):
    model_config = ConfigDict(extra='forbid')

    city: str = Field(min_length=1, max_length=100)


class WeatherOutput(BaseModel):
    model_config = ConfigDict(extra='forbid')

    city: str
    forecast: str
    source: str


class WeatherPlugin(Plugin):
    def __init__(self) -> None:
        super().__init__(PluginManifest(
            id=PLUGIN_ID,
            name='Weather demo',
            version='0.1.0',
            compatibility={'core': '>=0.1.0,<1'},
            capabilities={'tools'},
            config_schema=WeatherConfig.model_json_schema(),
        ))

    def register(self, registrar: PluginRegistrar) -> None:
        async def handler(inp: WeatherInput) -> WeatherOutput:
            return WeatherOutput(city=inp.city, forecast='sunny', source='simulated')

        registrar.add_tool(
            ToolDefinition(
                id=TOOL_ID,
                name='Demo forecast',
                description='Return a simulated forecast for a city. The result is not live weather.',
                version='1.0.0',
                permissions={'tools:execute'},
                risk_level='read_only',
                input_schema=WeatherInput.model_json_schema(),
                output_schema=WeatherOutput.model_json_schema(),
            ),
            input_model=WeatherInput,
            output_model=WeatherOutput,
            handler=handler,
        )

    async def health(self) -> PluginHealth:
        return PluginHealth(status='ok')
