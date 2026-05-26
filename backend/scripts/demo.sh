#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$BACKEND_DIR"

run_step() {
  local cmd="$1"
  echo
  echo "$ $cmd"
  eval "$cmd"
}

extract_job_id() {
  sed -E 's/.*"jobId"[[:space:]]*:[[:space:]]*"([^"]+)".*/\1/'
}

extract_status() {
  sed -E 's/.*"status"[[:space:]]*:[[:space:]]*"([^"]+)".*/\1/'
}

wait_for_api() {
  local timeout_seconds="${1:-60}"
  local elapsed=0

  echo
  echo "Waiting for API to be ready..."

  while [ "$elapsed" -lt "$timeout_seconds" ]; do
    if curl -fsS http://localhost:8000/docs >/dev/null 2>&1; then
      echo "API is ready."
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done

  echo "Timed out waiting for API" >&2
  return 1
}

wait_for_job() {
  local job_id="$1"
  local timeout_seconds="${2:-120}"
  local elapsed=0

  while [ "$elapsed" -lt "$timeout_seconds" ]; do
    local poll_cmd="curl -sS \"http://localhost:8000/api/v1/jobs/${job_id}\""
    echo
    echo "$ $poll_cmd"
    local job_json
    job_json=$(curl -sS "http://localhost:8000/api/v1/jobs/${job_id}")
    echo "$job_json"

    local status
    status=$(echo "$job_json" | extract_status)

    if [ "$status" = "succeeded" ] || [ "$status" = "failed" ]; then
      return 0
    fi

    sleep 2
    elapsed=$((elapsed + 2))
  done

  echo "Timed out waiting for job ${job_id}" >&2
  return 1
}

echo "=== Deckify Interview Demo (bash) ==="

run_step "docker compose up -d --build"
wait_for_api 60

echo
echo "--- Forced Failure Demo ---"
export DECK_FAIL_PROB=1.0
run_step "docker compose up -d --force-recreate api worker"
wait_for_api 60

echo
fail_trigger_cmd='curl -sS -X POST "http://localhost:8000/api/v1/deck/generate" -H "Content-Type: application/json" -d "{\"templateId\":1}"'
echo "$ $fail_trigger_cmd"
fail_job_json=$(curl -sS -X POST "http://localhost:8000/api/v1/deck/generate" -H "Content-Type: application/json" -d '{"templateId":1}')
echo "$fail_job_json"
fail_job_id=$(echo "$fail_job_json" | extract_job_id)
wait_for_job "$fail_job_id" 120

echo
echo "--- Success Demo ---"
export DECK_FAIL_PROB=0.0
run_step "docker compose up -d --force-recreate api worker"
wait_for_api 60

echo
success_trigger_cmd='curl -sS -X POST "http://localhost:8000/api/v1/deck/generate" -H "Content-Type: application/json" -d "{\"templateId\":1}"'
echo "$ $success_trigger_cmd"
success_job_json=$(curl -sS -X POST "http://localhost:8000/api/v1/deck/generate" -H "Content-Type: application/json" -d '{"templateId":1}')
echo "$success_job_json"
success_job_id=$(echo "$success_job_json" | extract_job_id)
wait_for_job "$success_job_id" 120

echo
echo "=== Demo Complete ==="