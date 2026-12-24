# MVP implementation notes

The dataset evaluator excludes rows with `Submission Error Code` 429. Existing dataset defect fields are never passed to evaluators; they remain available as source data only for later human-reviewed comparison. Image artifact URLs are not downloaded as if they were image bytes.

With no Vision API key, Vision returns `NOT_EVALUATED`. OCR requires both the `pytesseract` Python package and a separately installed Tesseract binary with Vietnamese/English language data. `PASS` requires all configured evaluators to complete without defects; unavailable evaluators result in `NEEDS_REVIEW`.

The handoff provider is semi-automated. The user sends the generated prompt to ChatGPT, and manually uploads the returned image. The Dream MCP direct provider intentionally raises `NotImplementedError` until an approved supported OAuth client is available.
