"""Host entry point for the weather Compose example."""
from uai_plugin_weatheragent import WeatherConfig, WeatherPlugin
from uai_runtime.app import from_env


def create_app():
    return from_env(additional_plugins=((WeatherPlugin(), WeatherConfig),))
