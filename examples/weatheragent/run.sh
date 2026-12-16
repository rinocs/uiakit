#!/usr/bin/env bash
set -euo pipefail

example_dir=$(cd -- "$(dirname -- "$0")" && pwd)
base_url=${UAI_BASE_URL:-http://127.0.0.1:8080}
: "${UAI_API_KEY:?Set UAI_API_KEY to the local admin credential}"
: "${UAI_MODEL:?Set UAI_MODEL to the configured tool-calling model ID}"

api() {
    local path=$1
    shift
    curl --fail-with-body --silent --show-error --max-time 150 \
        -H "Authorization: Bearer $UAI_API_KEY" -H 'Content-Type: application/json' \
        "$@" "${base_url%/}$path"
}

headers=$(api /v1/plugins -D - -o /dev/null)
etag=$(awk 'tolower($1) == "etag:" { sub(/\r$/, "", $2); print $2 }' <<< "$headers")
if [[ -z "$etag" ]]; then
    printf '%s\n' 'The gateway did not return a plugin configuration ETag.' >&2
    exit 1
fi
api /v1/plugins/org.uai.weatheragent -X PUT -H "If-Match: $etag" \
    --data '{"enabled":true,"config":{}}' | jq -e '
    if .applied == true then true else error("Weather plugin activation is pending. Check its status in the Plugins page.") end
' >/dev/null

assistant=$(jq --arg model "$UAI_MODEL" '. + {model: $model}' "$example_dir/assistant.json")
assistant_id=$(api /v1/assistants --data "$assistant" | jq -er '.id')
conversation=$(jq -n --arg id "$assistant_id" '{assistant_id: $id}')
conversation_id=$(api /v1/conversations --data "$conversation" | jq -er '.id')

events=$(mktemp)
trap 'rm -f -- "$events"' EXIT
api "/v1/conversations/$conversation_id/messages" --no-buffer \
    -H 'Idempotency-Key: weather-demo' --data '{"content":"Give me the demo forecast for Rome."}' | tee "$events"
run_id=$(sed -n 's/^data: //p' "$events" | jq -ser 'last | select(.event_type == "response.completed") | .run_id')
api "/v1/audit-events?run_id=$run_id" | jq -e 'any(.[];
    .action == "tool_execution.completed" and .details.tool_id == "org.uai.weatheragent.weather")' >/dev/null
printf '\nVerified forecast tool execution for run %s.\n' "$run_id"
