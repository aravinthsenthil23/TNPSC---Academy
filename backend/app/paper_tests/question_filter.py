"""Conservative checks for question papers and answer-only pages."""

import re
import unicodedata

ANSWER_ROW = re.compile(
    r"(?<!\w)\d{1,3}[.)]?[ \t]+"
    + r"[ \t]*".join(rf"[([]?[ \t]*{label}[ \t]*[)\]]?" for label in "ABCDE")
    + r"(?![A-Za-z])",
    re.IGNORECASE,
)
ANSWER_KEY_ROW = re.compile(r"(?m)^[ \t]*\d{1,3}[.)]?[ \t]*[-:.)]?[ \t]*[([]?[A-E][)\]]?[ \t]*$", re.IGNORECASE)
ANSWER_TITLE = re.compile(
    r"(?im)^[ \t]*(?:omr(?:[ \t]+(?:sheet|answer[ \t]+sheet))?|answer[ \t]+(?:sheet|key)|விடைத்தாள்|விடைக்குறிப்பு)[ \t]*[:.-]?[ \t]*$"
)
BUBBLE_FIELDS = (
    r"\broll\s*(?:no|number)|\breg(?:istration)?\s*(?:no|number)",
    r"\bmobile\s*(?:no|number)",
    r"\bexam\s*code",
    r"\btest\s*(?:no|number)",
    r"\bstudent[’']?s?\s*name",
    r"\b(?:correct|wrong)\s*methods?",
    r"\bbatch\s*time",
)
ANSWER_GRID_HEADING = re.compile(r"\b(?:q|[0o])\s*\.?\s*no\s*\.?\s*answers?\b", re.I)
FORM_START = re.compile(r"(?im)^\s*(?:student[’']?s?\s*name|roll\s*(?:no|number)|reg(?:istration)?\s*no)\b")
PAPER_FOOTER = re.compile(r"(?im)^[ \t]*(?:\d{1,3}[ \t]+)?TAMIL ELIGIBILITY TEST(?:[ \t]*&[ \t]*(?:\n[ \t]*)?GENERAL STUDIES)?[ \t]*$")
TURN_OVER = re.compile(r"(?im)^[ \t]*\[?[ \t]*TURN[ \t]+OVER[ \t]*\]?[ \t]*$")
METADATA = re.compile(
    r"^(?:q\s*(?:no|number)\.?\s*answers?|roll\s*(?:no|number)\.?|"
    r"exam\s*code|student[’']?s?\s*name|mobile\s*(?:no|number)|batch\s*time|subject)"
    r"\s*[:.\-_ ]*$", re.IGNORECASE,
)


def is_answer_only_page(text: str) -> bool:
    text = unicodedata.normalize("NFKC", text)
    rows = len(ANSWER_ROW.findall(text))
    fields = sum(bool(re.search(field, text, re.IGNORECASE)) for field in BUBBLE_FIELDS)
    methods = re.search(r"\b(?:correct|wrong)\s*methods?\b", text, re.IGNORECASE)
    grid_headings = len(ANSWER_GRID_HEADING.findall(text))
    if rows >= 8 or (rows >= 2 and fields >= 2) or (fields >= 4 and (methods or grid_headings >= 2)):
        return True
    return bool(ANSWER_TITLE.search(text) and (
        fields >= 2 or len(ANSWER_KEY_ROW.findall(text)) >= 2 or rows >= 2
    ))


def trim_page_artifacts(text: str) -> str:
    """Cut a recognized footer or a mistakenly attached answer-sheet header."""
    form_start = FORM_START.search(text)
    if form_start and is_answer_only_page(text[form_start.start():]):
        text = text[:form_start.start()]
    footer = PAPER_FOOTER.search(text)
    if footer and TURN_OVER.search(text, footer.end()):
        text = text[:footer.start()]
    else:
        footer = TURN_OVER.search(text)
        if footer:
            text = text[:footer.start()]
    return text.rstrip()


def is_readable_question(text: str, choices: list[dict]) -> bool:
    if len(choices) < 2 or METADATA.fullmatch(text.strip()):
        return False
    if all(re.fullmatch(r"[([]?\s*" + choice["label"] + r"\s*[)\]]?\s*\.?", choice["text"].strip(), re.IGNORECASE)
           for choice in choices):
        return False
    # Accept readable English/Tamil stems as well as expression-only questions.
    words = re.findall(r"[^\W\d_]+", text, re.UNICODE)
    readable_words = [word for word in words if len(word) > 1 and word not in {"frac", "dfrac", "times", "div"}]
    if readable_words:
        return True
    return len(re.findall(r"\d|[A-Za-z]", text)) >= 2 and bool(re.search(r"[+−×÷*/=^]|\\(?:d?frac|sqrt)", text))


def question_page_groups(pages: list[tuple[int, str]], ignored: set[int]) -> list[list[tuple[int, str]]]:
    """Keep page breaks around excluded sheets so text cannot bleed into a question."""
    groups: list[list[tuple[int, str]]] = []
    for page in pages:
        if page[0] in ignored:
            continue
        if not groups or page[0] != groups[-1][-1][0] + 1:
            groups.append([])
        groups[-1].append(page)
    return groups
