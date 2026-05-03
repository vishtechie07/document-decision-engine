# Sample Documents

Included for quick demos:

- **`demo_policy.txt`** — UTF-8 text with parties, dates, liability, compliance, and signature blocks (no PDF required).

Upload from the compose project directory:

```bash
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@sample_docs/demo_policy.txt" \
  -F "document_type=policy"

curl -X POST "http://localhost:8000/api/documents/process/REPLACE_WITH_ID"
```

 `.pdf`, `.docx`, legacy `.doc` (antiword in Docker), and `.txt` are accepted. Scanned PDFs use OCR (Tesseract) when extracted text is sparse.
