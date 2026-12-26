"""Rule-based (LLM-free) metadata classifier for TNPSC documents."""

from __future__ import annotations

from datetime import date
import re

from app.tnpsc_scraper.schemas import (
    DiscoveredLink,
    DocType,
    ExamGroup,
    ScrapedDocument,
    key_priority_for,
)
from app.tnpsc_scraper.url_utils import is_pdf_url

_MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_DATE_DMY_RE = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")
_DATE_ISO_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DATE_TEXT_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)[,\s]+(\d{4})\b"
)
_YEAR_RE = re.compile(r"\b(20\d{2}|19\d{2})\b")
_SUBJECT_CODE_RE = re.compile(r"\b(?:Code|Sub\.?\s*Code|Paper\s*Code)[:\s-]*([0-9]{3,4}[A-Z]?)\b", re.I)
_INLINE_CODE_RE = re.compile(r"\((\d{3,4}[A-Z]?)\)")


def _safe_date(year: int, month: int, day: int) -> date | None:
    if not (1990 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31):
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_exam_date(text: str | None) -> tuple[date | None, int | None]:
    """Extract ISO date (YYYY-MM-DD) and exam year from raw TNPSC text/URL."""
    if not text:
        return None, None

    match = _DATE_ISO_RE.search(text)
    if match:
        parsed = _safe_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if parsed:
            return parsed, parsed.year

    match = _DATE_DMY_RE.search(text)
    if match:
        parsed = _safe_date(int(match.group(3)), int(match.group(2)), int(match.group(1)))
        if parsed:
            return parsed, parsed.year

    match = _DATE_TEXT_RE.search(text)
    if match:
        month = _MONTH_MAP.get(match.group(2).lower())
        if month:
            parsed = _safe_date(int(match.group(3)), month, int(match.group(1)))
            if parsed:
                return parsed, parsed.year

    year_match = _YEAR_RE.search(text)
    if year_match:
        yr = int(year_match.group(1))
        if 1990 <= yr <= 2100:
            return None, yr
    return None, None


_NOISE_PDF_PATTERNS = (
    "regulation-tnpsc.pdf",
    "rules-of-procedure.pdf",
    "annexure_may2012.pdf",
    "check-slip",
    "checklist",
    "concurrence-checklist",
    "dpc-faq",
    "con-faq",
    "dcd-faq",
    "hy_identicert",
    "hy_instructions",
    "list_of_alloweded_books",
    "ins_appearing",
    "profi_notn",
)


def classify_doc_type(url: str, title: str, context: str = "", key_hint: str | None = None) -> DocType:
    """Classify document type strictly from URL path, title, and parent row context."""
    u = url.lower()
    combined = f"{u} {title} {context} {key_hint or ''}".lower()

    if any(pat in u for pat in _NOISE_PDF_PATTERNS):
        return "other"
    # Official objective/descriptive question papers without answer keys.
    if (
        "/otwoanskeys/" in u
        or "/dptpreviousyearquestion/" in u
        or "/descriptive-question" in u
        or "/descriptive/" in u
        or "question_paper_withoutkey" in combined
        or "without tentative answer" in combined
    ):
        return "question_paper"
    if "answerkeyfinalresult" in u or "final_key" in u or "final key" in combined or "final answer" in combined:
        return "final_key"
    if "tentative" in combined or "tentativesubjects" in combined:
        return "tentative_key"
    if "answerkey" in u or "answer key" in combined or "key answer" in combined:
        return "final_key" if "final" in combined else "tentative_key"
    if "addendum" in combined or "corrigendum" in combined:
        return "addendum"
    if "notification" in combined or "advt" in combined:
        return "notification"
    if "result" in combined or "selection list" in combined or "rank list" in combined:
        return "result"
    if (
        "previous-question" in combined
        or "question_paper" in u
        or "question paper" in combined
        or "questionpaper" in u
        or (is_pdf_url(url) and "question" in combined)
    ):
        return "question_paper"
    return "other"


def classify_exam_group(text: str) -> ExamGroup:
    """Classify TNPSC examination group via regex/keywords."""
    s = " ".join(text.split()).lower()
    if re.search(r"\bgroup[\s-]*iv\b|\bgroup[\s-]*4\b|\bgrp[\s-]*4\b|\bccse[\s-]*iv\b", s):
        return "Group IV"
    if re.search(r"\bvao\b|village administrative officer", s):
        return "VAO"
    if re.search(r"\bgroup[\s-]*ii\s*/?\s*iia\b|\bgroup[\s-]*2\s*a?\b|\bgrp[\s-]*2\b|\bccse[\s-]*ii\b|\bgroup[\s-]*iia\b", s):
        return "Group II/IIA"
    if re.search(r"\bgroup[\s-]*i\b|\bgroup[\s-]*1\b|\bgrp[\s-]*1\b|\bccse[\s-]*i\b", s):
        return "Group I"
    if re.search(r"combined technical|cts\b|technical services|assistant engineer|\bae\b|combined engineering", s):
        return "Combined Technical"
    return "Other"


def extract_subject_code(text: str) -> str | None:
    """Extract numeric 3-4 digit TNPSC subject/paper code when present."""
    match = _SUBJECT_CODE_RE.search(text)
    if match:
        return match.group(1).upper()
    inline = _INLINE_CODE_RE.search(text)
    if inline:
        return inline.group(1).upper()
    return None


def classify_link(link: DiscoveredLink) -> ScrapedDocument:
    """Convert a raw DiscoveredLink into a normalized ScrapedDocument."""
    clean_title = " ".join(link.title.split())[:500] or link.url
    combined_context = " ".join(part for part in (clean_title, link.context_text, link.subject_name or "", link.url) if part)
    doc_type = classify_doc_type(link.url, clean_title, link.context_text, link.key_hint)
    exam_group = classify_exam_group(combined_context)

    exam_date, exam_year = parse_exam_date(link.exam_date_raw)
    if exam_date is None and exam_year is None:
        exam_date, exam_year = parse_exam_date(combined_context)
    elif exam_date is None:
        parsed_date, parsed_year = parse_exam_date(combined_context)
        if parsed_date is not None:
            exam_date = parsed_date
            exam_year = parsed_year

    subject_code = link.subject_code or extract_subject_code(combined_context)
    subject_name = " ".join((link.subject_name or "").split())[:240] or None

    return ScrapedDocument(
        canonical_url=link.url,
        title=clean_title,
        doc_type=doc_type,
        exam_group=exam_group,
        exam_date=exam_date,
        exam_year=exam_year,
        subject_code=subject_code,
        subject_name=subject_name,
        source_page_url=link.source_page_url,
        discovery_source=link.discovery_source,
        key_priority=key_priority_for(doc_type),
    )
