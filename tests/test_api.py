from fastapi.testclient import TestClient
from app.main import app
import os
import tempfile

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    payload = r.json()
    assert payload["service"] == "doc-decision-engine"
    assert payload["status"] in ("healthy", "degraded")


def test_list_documents():
    r = client.get("/api/documents/")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_decision_history():
    r = client.get("/api/decisions/history")
    assert r.status_code == 200


def test_upload_txt():
    with tempfile.NamedTemporaryFile(
        suffix=".txt", delete=False, mode="w"
    ) as f:
        f.write(
            "John Doe has an annual income of $85,000. "
            "He has been employed at Acme Corp for 5 years. "
            "His credit score is 720."
        )
        filepath = f.name

    with open(filepath, "rb") as f:
        r = client.post(
            "/api/documents/upload",
            files={"file": ("test_doc.txt", f, "text/plain")},
            data={"document_type": "financial"}
        )

    assert r.status_code == 200
    assert r.json()["status"] == "uploaded"
    os.unlink(filepath)
