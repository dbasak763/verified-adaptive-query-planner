#!/usr/bin/env bash
set -euo pipefail

container_name="vaqp-smoke-${GITHUB_RUN_ID:-local}"
cleanup() {
  docker rm -f "$container_name" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker run --detach --name "$container_name" --read-only \
  --tmpfs /tmp:mode=1777 --tmpfs /data:mode=1777 \
  --publish 18080:8080 vaqp:ci >/dev/null

for attempt in {1..30}; do
  if curl --fail --silent http://127.0.0.1:18080/readyz >/dev/null; then
    break
  fi
  if [[ "$attempt" == "30" ]]; then
    docker logs "$container_name"
    exit 1
  fi
  sleep 1
done

curl --fail --silent http://127.0.0.1:18080/healthz
curl --fail --silent http://127.0.0.1:18080/capabilities
curl --fail --silent --request POST http://127.0.0.1:18080/query \
  --header 'content-type: application/json' \
  --data '{"question":"Which model was produced by pipeline-rag-eval?"}'
