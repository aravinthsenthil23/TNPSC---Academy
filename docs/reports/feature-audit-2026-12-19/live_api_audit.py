"""Read-only checks; prints response shapes and aggregate counts, not learner records."""
import json
import time
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"
paths = [
    "/health", "/ready", "/examinations", "/tests", "/tests/recommended",
    "/tests/practice-pool", "/results/me", "/practice-scan/stats",
    "/tnpsc/papers", "/tnpsc/stats", "/tnpsc/questions?limit=1",
    "/tnpsc/questions?exam=Group%20IV&year=2025&limit=100",
    "/previous-papers", "/previous-questions/trends", "/notifications",
    "/analytics/me/dashboard", "/analytics/me/summary", "/analytics/me/subjects",
    "/analytics/me/mastery", "/analytics/me/syllabus-progress",
    "/analytics/me/activity/calendar", "/analytics/me/reports",
    "/learning/dashboard", "/learning/categories", "/study-materials",
    "/flashcards/decks", "/bookmarks", "/personal-notes",
    "/auth/me", "/admin/questions",
]

for path in paths:
    started = time.monotonic()
    result = {"path": path}
    try:
        with urllib.request.urlopen(BASE + "/api/v1" + path, timeout=25) as response:
            result["http_status"] = response.status
            body = json.load(response)
        data = body.get("data", body) if isinstance(body, dict) else body
        result["shape"] = type(data).__name__
        if isinstance(data, list):
            result["count"] = len(data)
        elif isinstance(data, dict):
            result["keys"] = list(data)
            for key in ("total", "eligible_questions", "status", "page", "pages"):
                if key in data:
                    result[key] = data[key]
            if "items" in data:
                result["item_count"] = len(data["items"])
            if path == "/tnpsc/stats":
                result["counts"] = data
    except urllib.error.HTTPError as exc:
        result["http_status"] = exc.code
    except Exception as exc:
        result["error"] = type(exc).__name__
    result["seconds"] = round(time.monotonic() - started, 3)
    print(json.dumps(result), flush=True)
