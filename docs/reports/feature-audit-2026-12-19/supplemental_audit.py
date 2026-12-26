"""Synthetic extraction checks and route inventory; no learner answer submissions."""
import json
import time
import httpx
import pymupdf

base = "http://127.0.0.1:8000/api/v1"
with httpx.Client(timeout=90) as client:
    schema = client.get(base + "/openapi.json").json()
    routes = {p: sorted(methods) for p, methods in schema.get("paths", {}).items()}
    print(json.dumps({"route_inventory": routes}), flush=True)
    for path in ("/tnpsc-scraper/documents", "/tnpsc-scraper/runs"):
        if base.split("8000")[-1] + path not in routes:
            continue
        response = client.get(base + path)
        data = response.json()
        print(json.dumps({"path": path, "http_status": response.status_code, "total": data.get("total")}), flush=True)
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "1. What is 2 + 2?\n(A) 3\n(B) 4\n(C) 5\n(D) 6", fontsize=18)
    fixtures = [
        ("invalid.pdf", b"not a PDF", "application/pdf"),
        ("audit-synthetic.pdf", document.tobytes(), "application/pdf"),
        ("audit-synthetic.png", page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png"), "image/png"),
    ]
    for filename, payload, mime in fixtures:
        started = time.monotonic()
        try:
            response = client.post(base + "/practice-scan/extract", files={"file": (filename, payload, mime)})
            body = response.json()
            data = body.get("data") or {}
            questions = data.get("questions", [])
            print(json.dumps({"fixture": filename, "http_status": response.status_code,
                              "question_count": data.get("question_count"),
                              "options_per_question": [len(q.get("options", [])) for q in questions],
                              "question_texts": [q.get("question_text") for q in questions],
                              "error_code": (body.get("error") or {}).get("code"),
                              "seconds": round(time.monotonic() - started, 2)}), flush=True)
        except Exception as exc:
            print(json.dumps({"fixture": filename, "error": type(exc).__name__}), flush=True)
