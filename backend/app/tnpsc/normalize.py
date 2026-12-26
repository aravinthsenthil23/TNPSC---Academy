"""Text safety, Tamil normalization, review validation, and stable deduplication."""

import hashlib
import re
import unicodedata

from app.tnpsc.schemas import ExtractedQuestion


def normalize_text(value: str | None) -> str | None:
    if not value:
        return None
    text = unicodedata.normalize("NFC", value)
    text = re.sub("\u0bcd\u200c", "\u0bcd", text)
    return " ".join(text.split()).strip() or None


def normalized_question_hash(en: str | None, ta: str | None, *, fallback: str | None = None) -> str:
    text = normalize_text(en) or normalize_text(ta) or fallback or ""
    text = text.casefold()
    text = re.sub(r"[\W\d_]+", "", text, flags=re.UNICODE)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def review_reasons(question: ExtractedQuestion) -> list[str]:
    reasons: list[str] = []
    if not normalize_text(question.question.en) and not normalize_text(question.question.ta):
        reasons.append("empty_question")
    for option in "ABCD":
        value = question.options.get(option)
        if value is None or not (normalize_text(value.en) or normalize_text(value.ta)):
            reasons.append(f"missing_option_{option}")
    if question.ticked_option is None:
        reasons.append("missing_tick_mark")
    tamil = " ".join((value.ta or "") for value in [question.question, *question.options.values()])
    if tamil:
        abnormal = sum(1 for char in tamil if ord(char) < 32 or (ord(char) < 127 and not (char.isalnum() or char.isspace() or char in ".,!?-()")))
        if abnormal / max(1, len(tamil)) > 0.12:
            reasons.append("suspected_legacy_font_garbling")
    return reasons


def normalized_question(question: ExtractedQuestion) -> ExtractedQuestion:
    data = question.model_dump()
    for lang in ("en", "ta"):
        data["question"][lang] = normalize_text(data["question"].get(lang))
    data["options"] = {k: {lang: normalize_text(v.get(lang)) for lang in ("en", "ta")} for k, v in data["options"].items()}
    return ExtractedQuestion.model_validate(data)
