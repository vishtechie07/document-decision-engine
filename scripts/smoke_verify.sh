#!/usr/bin/env sh
set -e
curl -sfS "${API:-http://localhost:8000}/health" >/dev/null
echo "OK: GET /health reachable"
