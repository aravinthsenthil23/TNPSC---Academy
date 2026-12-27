"""Provider contract tests without network access."""

import json
from types import SimpleNamespace

import pytest

from app.paper_tests import research as module
from app.paper_tests.calculation import calculate_answer


@pytest.mark.asyncio
async def test_google_grounding_uses_returned_evidence_only(monkeypatch):
    seen = []
    url = "https://www.tn.gov.in/"
    response = SimpleNamespace(
        text='{"correct_option":"A","confidence":95,"explanation":"Chennai is the capital."}',
        candidates=[SimpleNamespace(grounding_metadata=SimpleNamespace(
            grounding_chunks=[SimpleNamespace(web=SimpleNamespace(uri=url, title="Tamil Nadu Government"))],
            grounding_supports=[SimpleNamespace(grounding_chunk_indices=[0])],
        ))],
    )

    async def generate_content(**kwargs):
        seen.append(kwargs)
        return response

    class Client:
        def __init__(self, **kwargs):
            self.aio = self
            self.models = SimpleNamespace(generate_content=generate_content)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

    async def no_vane(prompt, *, query):
        return None

    monkeypatch.setattr(module, "vane_search", no_vane)
    monkeypatch.setattr(module.genai, "Client", Client)
    monkeypatch.setattr(module, "get_settings", lambda: SimpleNamespace(
        is_gemini_configured=True, GEMINI_API_KEY="mock-key", GEMINI_MODEL="mock-model",
    ))
    monkeypatch.setattr(module, "validate_safe_external_url", lambda value: value)
    result = await module.research("What is the capital of Tamil Nadu?", [
        {"label": "A", "text": "Chennai"}, {"label": "B", "text": "Madurai"},
    ])
    assert seen[0]["config"].tools[0].google_search is not None
    assert result["verification_status"] == "VERIFIED_BY_GOOGLE"
    assert result["sources"] == [{"title": "Tamil Nadu Government", "url": url, "snippet": ""}]
    assert result["correct_option"] == "A"


@pytest.mark.asyncio
async def test_search_evidence_rejects_local_addresses():
    result = await module.public_sources([
        {"title": "localhost", "url": "http://127.0.0.1:8000/"},
        {"title": "metadata", "url": "http://169.254.169.254/"},
        {"title": "unsupported URL", "url": "javascript:alert(1)"},
    ])
    assert result == []
@pytest.mark.asyncio
async def test_vane_uses_only_cited_sources_when_scoring(monkeypatch):
    async def search(prompt, *, query):
        assert prompt.startswith("Search the web")
        assert "24" in query
        return (
            '{"correct_option":"C","confidence":95,"explanation":"Use prime factors [2]."}',
            [
                {"url": "https://example.com/irrelevant", "title": "Uncited", "snippet": "Other content"},
                {"url": "https://example.com/lcm", "title": "LCM", "snippet": "Take the highest powers of prime factors."},
                {"url": "http:///url?bad=redirect", "title": "Malformed", "snippet": "Do not cite this."},
            ],
        )

    def validate(url):
        if "http:///" in url:
            raise ValueError("invalid host")
        return url

    monkeypatch.setattr(module, "vane_search", search)
    monkeypatch.setattr(module, "get_settings", lambda: SimpleNamespace(is_gemini_configured=False))
    monkeypatch.setattr(module, "validate_safe_external_url", validate)
    result = await module.research("Which number is a common multiple?", [
        {"label": "A", "text": "1"}, {"label": "C", "text": "24"},
    ])
    assert result["verification_status"] == "VERIFIED_BY_VANE"
    assert result["correct_option"] == "C"
    assert [source["url"] for source in result["sources"]] == ["https://example.com/lcm"]


def test_vane_selects_configured_model_not_first_provider():
    from app.paper_tests.vane import select_model

    models = [
        {"id": "other", "chatModels": [{"key": "different-model"}]},
        {"id": "gemini", "chatModels": [{"key": "models/gemini-3.5-flash-lite"}]},
    ]
    assert select_model(models, "chatModels", "gemini-3.5-flash-lite") == {
        "providerId": "gemini", "key": "models/gemini-3.5-flash-lite",
    }


def test_vane_ignores_malformed_search_rows():
    from app.paper_tests.vane import response_sources

    assert response_sources({"sources": [None, {"metadata": "invalid"}, {
        "content": "Evidence", "metadata": {"url": "https://example.com", "title": "Example"},
    }]}) == [
        {"url": "https://example.com", "title": "Example", "snippet": "Evidence"},
    ]


def test_local_calculations_resolve_the_unanswered_exam_items():
    items = [
        (
            "Find the smallest five digit number exactly divisible by 16, 24, 36 and 54.",
            [{"label": label, "text": text} for label, text in [("A", "10432"), ("B", "10064"), ("C", "10368"), ("D", "10362"), ("E", "Answer not known")]],
            "C",
        ),
        (
            "If (a + b) : (b + c) : (c + a) = 6 : 7 : 8 and a + b + c = 14, find c.",
            [{"label": label, "text": text} for label, text in [("A", "6"), ("B", "8"), ("C", "14"), ("D", "7"), ("E", "Answer not known")]],
            "A",
        ),
        (
            "The value of 0.0101",
            [{"label": label, "text": text} for label, text in [("A", "0.1"), ("B", "0.11"), ("C", "1"), ("D", "1.1"), ("E", "Answer not known")]],
            "C",
        ),
        (
            "In an examination out of 480 students, 85% of the girls and 70% of the boys passed. How many boys appeared if total pass percentage was 75%?",
            [{"label": label, "text": text} for label, text in [("A", "370"), ("B", "360"), ("C", "340"), ("D", "320"), ("E", "Answer not known")]],
            "D",
        ),
        (
            "The solution of (2x −1)2 = 9 is equal to",
            [{"label": label, "text": text} for label, text in [("A", "−1"), ("B", "2"), ("C", "−1, 2"), ("D", "1, 2"), ("E", "Answer not known")]],
            "C",
        ),
        (
            "If the ratio of volumes of two cones is 2 : 3 and the ratio of the radii of their bases is 1 : 2, then the ratio of their heights will be?",
            [{"label": label, "text": text} for label, text in [("A", "3 : 8"), ("B", "8 : 3"), ("C", "9 : 2"), ("D", "8 : 1"), ("E", "Answer not known")]],
            "B",
        ),
        (
            "Sathish Kumar borrowed Rs. 52,000 on simple interest. After 4 years the total amount was Rs. 79,040. Find the rate.",
            [{"label": label, "text": text} for label, text in [("A", "11%"), ("B", "12%"), ("C", "13%"), ("D", "14%"), ("E", "Answer not known")]],
            "C",
        ),
        (
            "Find the compound interest on Rs. 9,600 at 12% per annum for 2 years 4 months. Compound annually.",
            [{"label": label, "text": text} for label, text in [("A", "Rs. 12,253"), ("B", "Rs. 12,524"), ("C", "Rs. 12,853"), ("D", "Rs. 12,653"), ("E", "Answer not known")]],
            "E",
        ),
        (
            "Simplify: 4356 2171 2185",
            [{"label": label, "text": text} for label, text in [("A", "0"), ("B", "1"), ("C", "4356"), ("D", "2171"), ("E", "Answer not known")]],
            "B",
        ),
        (
            "The value of the motor cycle 2 years ago was Rs.70,000. It depreciates at 4%. Find the present value.",
            [{"label": label, "text": text} for label, text in [("A", "Rs. 67,000"), ("B", "Rs. 50,000"), ("C", "Rs. 64,512"), ("D", "Rs. 66,000"), ("E", "Answer not known")]],
            "C",
        ),
        (
            "Solve: - y = × 3 3 y",
            [{"label": label, "text": text} for label, text in [("A", "±2"), ("B", "2"), ("C", "-2"), ("D", "4/3"), ("E", "Answer not known")]],
            "A",
        ),
        (
            "Find the LCM of (23 × 3 × 52 × 7), (24 × 32 × 5 × 72 × 11) and (2 × 33 × 54)",
            [{"label": label, "text": text} for label, text in [("A", "24 × 33 × 54"), ("B", "2 × 3 × 7 × 5 × 11"), ("C", "24 × 33 × 54 × 72 × 11"), ("D", "24 × 34 × 54 × 7"), ("E", "Answer not known")]],
            "C",
        ),
    ]
    for question, options, expected in items:
        if question.startswith("Solve"):
            source_context = "20. Solve: 4y/3 - y = 2/3 × 2/y"
        elif question.startswith("The value of 0.0101"):
            source_context = "4. The value of (0.1×0.1+0.01×0.01)/0.0101"
        else:
            source_context = ""
        result = calculate_answer(question, options, source_context)
        assert result is not None, question
        assert result["correct_option"] == expected, question
        if question.startswith("Find the compound interest"):
            assert "No listed numeric choice answers the question" in result["explanation"]


@pytest.mark.asyncio
async def test_research_marks_reproducible_calculation_as_verified(monkeypatch):
    monkeypatch.setattr(module, "get_settings", lambda: SimpleNamespace())
    result = await module.research(
        "The value of the motor cycle 2 years ago was Rs.70,000. It depreciates at 4%. Find the present value.",
        [
            {"label": "A", "text": "Rs. 67,000"}, {"label": "B", "text": "Rs. 50,000"},
            {"label": "C", "text": "Rs. 64,512"}, {"label": "D", "text": "Rs. 66,000"},
            {"label": "E", "text": "Answer not known"},
        ],
    )
    assert result["correct_option"] == "C"
    assert result["verification_status"] == "VERIFIED_BY_CALCULATION"


@pytest.mark.asyncio
async def test_vane_without_citations_cannot_verify_a_high_confidence_answer(monkeypatch):
    async def search(prompt, *, query):
        return '{"correct_option":"A","confidence":100,"explanation":"No citation."}', []

    async def no_web(query):
        return []

    monkeypatch.setattr(module, "vane_search", search)
    monkeypatch.setattr(module, "web_sources", no_web)
    monkeypatch.setattr(module, "get_settings", lambda: SimpleNamespace(is_gemini_configured=False))
    result = await module.research("Pick an option.", [
        {"label": "A", "text": "One"}, {"label": "B", "text": "Two"},
    ])
    assert result["verification_status"] == "PROVISIONAL_AI"
    assert result["sources"] == []


@pytest.mark.asyncio
async def test_gemini_request_retries_rate_limit(monkeypatch):
    module._GEMINI_NEXT_REQUEST_AT = 0
    calls = 0

    class RateLimited(Exception):
        code = 429
        response = SimpleNamespace(headers={"retry-after": "0"})

    async def generate_content(**kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RateLimited("Too many requests")
        return "ok"

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    result = await module.generate_content(
        client, SimpleNamespace(GEMINI_REQUEST_MIN_INTERVAL_SECONDS=0), model="test",
    )
    assert result == "ok"
    assert calls == 2


@pytest.mark.asyncio
async def test_batch_verifies_eight_questions_with_one_model_request_and_isolated_evidence(monkeypatch):
    calls = []
    items = {
        f"key-{index}": (f"Which statement is correct for subject {index}?", [
            {"label": "A", "text": "First choice"}, {"label": "B", "text": "Second choice"},
        ], "") for index in range(8)
    }

    async def sources(query):
        index = int(query.split("subject ")[1].split("?")[0])
        return [{"title": f"Reference {index}", "url": f"https://example.com/{index}",
                 "snippet": f"Reference for subject {index} directly supports the first choice."}]

    async def generate(_client, _settings, **kwargs):
        calls.append(kwargs)
        payload = json.loads(kwargs["contents"].split("\n", 1)[1])
        assert len(payload) == 8
        rows = []
        for entry in payload:
            number = entry["item"]
            assert entry["sources"][0]["snippet"].startswith(f"Reference for subject {number}")
            quote = entry["sources"][0]["snippet"]
            if number == 6:
                quote = payload[5]["sources"][0]["snippet"]
            rows.append({"item": number, "correct_option": "A", "confidence": 90, "explanation": "Supported.",
                         "supporting_sources": [0 if number != 7 else 1], "evidence_quote": quote})
        rows.append({"item": 99, "correct_option": "invalid"})
        return SimpleNamespace(text=json.dumps({"answers": rows}))

    class Client:
        def __init__(self, **_kwargs):
            self.aio = self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            pass

    monkeypatch.setattr(module, "_GEMINI_RATE_LIMIT_UNTIL", 0)
    monkeypatch.setattr(module, "get_settings", lambda: SimpleNamespace(
        is_gemini_configured=True, GEMINI_API_KEY="mock", GEMINI_MODEL="mock", GEMINI_EVALUATION_MODEL="mock",
    ))
    monkeypatch.setattr(module, "web_sources", sources)
    monkeypatch.setattr(module, "generate_content", generate)
    monkeypatch.setattr(module.genai, "Client", Client)
    verified = await module.research_batch(items)
    assert len(calls) == 1
    assert set(verified) == {f"key-{index}" for index in range(6)}
    assert all(item["verification_status"] == "VERIFIED_BY_WEB" for item in verified.values())


def test_cache_does_not_conflate_math_notation_or_pdf_context():
    options = [{"label": "A", "text": "2"}]
    assert module.cache_key("Solve x²", options) != module.cache_key("Solve x2", options)
    assert module.cache_key("Solve x²", options, "x² = 4") != module.cache_key("Solve x²", options, "x² = 9")


@pytest.mark.asyncio
async def test_grounding_limit_does_not_block_evidence_synthesis(monkeypatch):
    class RateLimited(Exception):
        code = 429
        response = SimpleNamespace(headers={"retry-after": "60"})

    async def generate(**kwargs):
        if kwargs.get("config"):
            raise RateLimited("Search quota")
        return "normal synthesis"

    monkeypatch.setattr(module, "_GEMINI_NEXT_REQUEST_AT", 0)
    monkeypatch.setattr(module, "_GEMINI_RATE_LIMIT_UNTIL", 0)
    monkeypatch.setattr(module, "_GEMINI_GROUNDING_LIMIT_UNTIL", 0)
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    settings = SimpleNamespace(GEMINI_REQUEST_MIN_INTERVAL_SECONDS=0)
    with pytest.raises(RateLimited):
        await module.generate_content(client, settings, attempts=1, fail_on_cooldown=True, config=SimpleNamespace(tools=[1]))
    assert await module.generate_content(client, settings, attempts=1, fail_on_cooldown=True) == "normal synthesis"


@pytest.mark.asyncio
async def test_fast_verification_waits_for_configured_eight_second_pacing(monkeypatch):
    time_now = 100.0
    sent = []

    async def sleep(delay):
        nonlocal time_now
        time_now += delay

    async def generate(**_kwargs):
        sent.append(time_now)
        return "ok"

    monkeypatch.setattr(module, "monotonic", lambda: time_now)
    monkeypatch.setattr(module.asyncio, "sleep", sleep)
    monkeypatch.setattr(module, "_GEMINI_NEXT_REQUEST_AT", 0)
    monkeypatch.setattr(module, "_GEMINI_RATE_LIMIT_UNTIL", 0)
    monkeypatch.setattr(module, "_GEMINI_GROUNDING_LIMIT_UNTIL", 0)
    settings = SimpleNamespace(GEMINI_REQUEST_MIN_INTERVAL_SECONDS=8)
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    for _ in range(3):
        assert await module.generate_content(
            client, settings, attempts=1, fail_on_cooldown=True, request_timeout=1,
        ) == "ok"
    assert sent == [100.0, 108.0, 116.0]


@pytest.mark.asyncio
async def test_unavailable_search_still_returns_provisional_answer(monkeypatch):
    async def no_vane(prompt, *, query):
        return None

    async def no_sources(query):
        return []

    class BadRequest(Exception):
        code = 400

    calls = 0

    async def generate_content(**kwargs):
        nonlocal calls
        calls += 1
        if calls < 3:
            raise BadRequest("Search is not available")
        return SimpleNamespace(text='{"correct_option":"E","confidence":82,"explanation":"The extracted expression is unreadable, so the not-known option applies."}')

    class Client:
        def __init__(self, **kwargs):
            self.aio = self
            self.models = SimpleNamespace(generate_content=generate_content)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

    settings = SimpleNamespace(
        is_gemini_configured=True, GEMINI_API_KEY="mock-key", GEMINI_MODEL="mock-model",
        GEMINI_EVALUATION_MODEL="mock-model", GEMINI_REQUEST_MIN_INTERVAL_SECONDS=0,
    )
    module._GEMINI_NEXT_REQUEST_AT = 0
    monkeypatch.setattr(module, "vane_search", no_vane)
    monkeypatch.setattr(module, "web_sources", no_sources)
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module.genai, "Client", Client)

    result = await module.research("Unreadable expression", [
        {"label": "A", "text": "1"}, {"label": "E", "text": "Answer not known"},
    ])
    assert calls == 3
    assert result["correct_option"] == "E"
    assert result["verification_status"] == "PROVISIONAL_AI"
