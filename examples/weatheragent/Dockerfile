FROM uai-runtime:0.1.0
USER root
COPY plugins/examples/weatheragent /opt/uai-plugin-weatheragent
RUN pip install --no-cache-dir --no-deps /opt/uai-plugin-weatheragent
COPY examples/weatheragent/runtime.py /app/weather_runtime.py
USER uai
