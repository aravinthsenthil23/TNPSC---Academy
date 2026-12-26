"""Unit tests for PaddleOCR primary engine and Tesseract fallback."""

from __future__ import annotations

from PIL import Image
import pytest

from app.core.config import get_settings
from app.services import document_extraction_service as des


def test_parse_paddle_v3_output() -> None:
    raw = [
        {
            "rec_texts": ["தமிழ்நாடு அரசுப் பணியாளர்", "Question 1"],
            "rec_scores": [0.92, 0.88],
        }
    ]
    text, conf, low = des._parse_paddle_output(raw)
    assert "தமிழ்நாடு" in text
    assert "Question 1" in text
    assert conf == 90.0
    assert low is False


def test_parse_paddle_v2_output() -> None:
    raw = [
        [
            ([[0, 0], [10, 0], [10, 10], [0, 10]], ("Option (A)", 0.95)),
            ([[0, 12], [10, 12], [10, 22], [0, 22]], ("Option (B)", 0.85)),
        ]
    ]
    text, conf, low = des._parse_paddle_output(raw)
    assert "Option (A)" in text
    assert "Option (B)" in text
    assert conf == 90.0
    assert low is False


def test_parse_paddle_empty_and_low_confidence() -> None:
    text, conf, low = des._parse_paddle_output([])
    assert text == ""
    assert conf == 0.0
    assert low is True

    text2, conf2, low2 = des._parse_paddle_output([{"rec_texts": ["blur"], "rec_scores": [0.42]}])
    assert text2 == "blur"
    assert conf2 == 42.0
    assert low2 is True


def test_run_ocr_prefers_paddle_and_falls_back_to_tesseract(monkeypatch: pytest.MonkeyPatch) -> None:
    img = Image.new("RGB", (64, 32), color="white")
    monkeypatch.setattr(get_settings(), "OCR_ENGINE", "paddleocr")

    monkeypatch.setattr(des, "_run_paddle_ocr", lambda _img: ("TNPSC Q1", 94.5, False))
    text, conf, low, method = des._run_ocr(img)
    assert (text, conf, low, method) == ("TNPSC Q1", 94.5, False, "PADDLEOCR")

    monkeypatch.setattr(des, "_run_paddle_ocr", lambda _img: None)
    monkeypatch.setattr(des, "_run_tesseract_ocr", lambda _img: ("Fallback Q1", 72.0, False))
    text2, conf2, low2, method2 = des._run_ocr(img)
    assert (text2, conf2, low2, method2) == ("Fallback Q1", 72.0, False, "TESSERACT_OCR")
