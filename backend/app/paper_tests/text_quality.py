"""Identify text that still contains glyphs from a broken PDF text layer."""

import re
import unicodedata

from app.paper_tests.question_filter import trim_page_artifacts

MATH_SYMBOLS = str.maketrans({"\uf02d": "−", "\uf0b4": "×", "\uf0b8": "÷", "\uf02b": "+", "\uf0b1": "±"})
BROKEN_GLYPHS = re.compile(r"[\ufffd\ue000-\uf8ff\x00-\x08\x0b\x0c\x0e-\x1f]|[□▯■]{2,}|à[®¯]")
TAMIL = re.compile(r"[\u0b80-\u0bff]")
RUPEE_PLACEHOLDER = re.compile(r"(?<![\w`])`[ \t]*(\d{1,3}(?:,\d{3})+(?:\.\d+)?)(?![\d`]|[.,]\d)")
DAMAGED_CONFIDENCE = 45


def has_broken_glyphs(text: str) -> bool:
    return bool(BROKEN_GLYPHS.search(text.translate(MATH_SYMBOLS)))


def clean_extracted_text(text: str) -> tuple[str, bool]:
    """Keep readable lines and prefixes. Never invent a missing transcription."""
    text = unicodedata.normalize("NFC", text.translate(MATH_SYMBOLS))
    text = RUPEE_PLACEHOLDER.sub(r"₹\1", text)
    if not BROKEN_GLYPHS.search(text):
        return text, False

    kept = []
    for line in text.splitlines():
        cleaned = BROKEN_GLYPHS.sub(" ", line).rstrip()
        # A line of broken glyphs and isolated digits is not a readable stem.
        if BROKEN_GLYPHS.search(line) and not any(char.isalpha() for char in cleaned) and not re.match(r"^\s*\d", line):
            continue
        kept.append(cleaned)
    return "\n".join(kept).strip(), True


def clean_extracted_options(options: list[dict]) -> tuple[list[dict], bool]:
    cleaned = []
    damaged = False
    for option in options:
        text, broken = clean_extracted_text(option["text"])
        trimmed = trim_page_artifacts(text)
        broken |= trimmed != text.rstrip()
        text = trimmed
        label = re.escape(option["label"])
        text = re.sub(rf"^\s*(?:\(\s*{label}\s*\)|\[\s*{label}\s*\]|{label}[.)](?=\s))", "", text, count=1, flags=re.I)
        text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
        damaged |= broken
        if text.strip():
            cleaned.append({**option, "text": text})
    return sorted(cleaned, key=lambda option: option["label"]), damaged


def question_quality(text: str, option_count: int, confidence: float) -> tuple[bool, bool, bool, int, float, int]:
    return option_count >= 4, confidence >= 70, bool(TAMIL.search(text)), option_count, confidence, len(text)


def missing_option_labels(labels) -> list[str]:
    ordered = sorted(set(labels))
    expected = "ABCDE" if "E" in ordered else "ABCD"
    return [label for label in expected if label not in ordered]
