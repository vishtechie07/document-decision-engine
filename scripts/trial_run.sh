#!/usr/bin/env sh
# End-to-end: upload demo_policy.txt, process, RAG ask. ENGINE_URL defaults to localhost:8000.
set -e
BASE="${ENGINE_URL:-http://localhost:8000}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEMO="$ROOT/sample_docs/demo_policy.txt"

command -v curl >/dev/null 2>&1 || { echo "curl is required" >&2; exit 1; }

echo ">>> Health"
curl -sfS "$BASE/health" >/dev/null || { echo "GET /health failed" >&2; exit 1; }
echo "OK"

if [ ! -f "$DEMO" ]; then
  echo "Missing $DEMO" >&2
  exit 1
fi

echo ">>> Upload"
UP=$(curl -sS --max-time 180 -X POST "$BASE/api/documents/upload" \
  -F "file=@$DEMO" -F "document_type=policy")
ID=$(printf '%s' "$UP" | sed -n 's/.*"id"[[:space:]]*:[[:space:]]*\([0-9]*\).*/\1/p' | head -1)
if [ -z "$ID" ]; then
  echo "Upload failed: $UP" >&2
  exit 1
fi
echo "Document id=$ID"

echo ">>> Process"
curl -sS --max-time 600 -X POST "$BASE/api/documents/process/$ID"

echo ""
Q="What does the liability section say about yearly limits?"
echo ">>> Ask"
echo "    $Q"
curl -sS --max-time 300 -X POST "$BASE/api/decisions/ask" \
  -H "Content-Type: application/json" \
  -d "{\"document_ids\": [$ID], \"question\": \"$Q\"}"

echo ""
echo ">>> Trial complete."
