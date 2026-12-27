"""Document validation, multi-format extraction (PyMuPDF/DOCX/XLSX/Text), Tamil+English OCR, cleaning & chunking."""

import csv
from dataclasses import dataclass
import hashlib
import io
import re
import unicodedata
import zipfile

import docx
import pymupdf
import openpyxl
from PIL import Image, ImageOps
import pytesseract

import threading
from typing import Any

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "md", "csv", "xlsx", "png", "jpg", "jpeg"}
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB decompression bomb guard


@dataclass
class ExtractedPageData:
    page_number: int
    text: str
    extraction_method: str
    ocr_confidence: float | None
    low_confidence_flag: bool
    has_tables: bool
    has_images: bool


@dataclass
class GeneratedChunkData:
    chunk_index: int
    content: str
    start_page: int | None
    end_page: int | None
    section_title: str | None
    language: str
    token_count: int
    content_checksum: str


def detect_tamil_or_english(text: str) -> str:
    """Deterministically detect Tamil, English, or mixed bilingual text using Unicode blocks."""
    tamil_chars = sum(1 for ch in text if "\u0b80" <= ch <= "\u0bff")
    latin_chars = sum(1 for ch in text if ("a" <= ch <= "z") or ("A" <= ch <= "Z"))
    total = tamil_chars + latin_chars
    if total == 0:
        return "en"
    tamil_ratio = tamil_chars / total
    if tamil_ratio >= 0.70:
        return "ta"
    if tamil_ratio >= 0.12:
        return "both"
    return "en"


def normalize_and_clean_text(raw_text: str) -> str:
    """Normalize Unicode (NFC preserving Tamil vowel-consonant ligatures) and strip extraction noise."""
    normalized = unicodedata.normalize("NFC", raw_text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    # Remove null bytes and non-printable control characters except tab/newline
    cleaned = "".join(
        ch for ch in normalized if ch in ("\n", "\t") or unicodedata.category(ch)[0] != "C"
    )
    # Collapse excessive horizontal whitespace while keeping paragraph breaks
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def validate_uploaded_document(filename: str, content: bytes) -> tuple[str, str, str]:
    """Validate extension, file size, magic bytes, zip safety, and return (ext, mime, sha256)."""
    settings = get_settings()
    if not content:
        raise AppException("Uploaded document is empty.", status_code=422, error_code="EMPTY_FILE")

    max_bytes = settings.KNOWLEDGE_MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise AppException(
            f"Document exceeds maximum allowed size of {settings.KNOWLEDGE_MAX_UPLOAD_MB} MB.",
            status_code=422,
            error_code="FILE_TOO_LARGE",
        )

    ext = filename.rsplit(".", 1)[-1].lower().strip() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise AppException(
            f"Unsupported file extension '.{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
            status_code=422,
            error_code="INVALID_FILE_TYPE",
        )

    mime_type: str
    if ext == "pdf":
        if not content.startswith(b"%PDF-"):
            raise AppException(
                "Invalid PDF file signature.", status_code=422, error_code="INVALID_FILE_SIGNATURE"
            )
        mime_type = "application/pdf"
    elif ext in ("docx", "xlsx"):
        if not content.startswith(b"PK\x03\x04"):
            raise AppException(
                f"Invalid {ext.upper()} archive signature.",
                status_code=422,
                error_code="INVALID_FILE_SIGNATURE",
            )
        # Decompression bomb guard
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise AppException(
                        "Archive exceeds safe decompression limit.",
                        status_code=422,
                        error_code="QUARANTINED_ARCHIVE",
                    )
        except AppException:
            raise
        except zipfile.BadZipFile as exc:
            raise AppException(
                "Corrupted Office document archive.",
                status_code=422,
                error_code="INVALID_FILE_SIGNATURE",
            ) from exc
        mime_type = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            if ext == "docx"
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    elif ext == "png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise AppException("Invalid PNG signature.", status_code=422, error_code="INVALID_FILE_SIGNATURE")
        mime_type = "image/png"
    elif ext in ("jpg", "jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            raise AppException("Invalid JPEG signature.", status_code=422, error_code="INVALID_FILE_SIGNATURE")
        mime_type = "image/jpeg"
    else:
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AppException(
                "Text/Markdown/CSV files must be UTF-8 encoded.",
                status_code=422,
                error_code="INVALID_ENCODING",
            ) from exc
        mime_type = {"txt": "text/plain", "md": "text/markdown", "csv": "text/csv"}[ext]

    checksum = hashlib.sha256(content).hexdigest()
    return ext, mime_type, checksum


_paddle_lock = threading.Lock()
_paddle_instance: Any = None
_paddle_init_failed = False


def _get_paddle_ocr() -> Any:
    """Lazy thread-safe singleton for PaddleOCR (supports v3.x and v2.x APIs)."""
    global _paddle_instance, _paddle_init_failed
    if _paddle_instance is not None:
        return _paddle_instance
    if _paddle_init_failed:
        return None
    with _paddle_lock:
        if _paddle_instance is not None:
            return _paddle_instance
        if _paddle_init_failed:
            return None
        try:
            from paddleocr import PaddleOCR  # type: ignore[import-not-found]
        except ImportError:
            logger.info("paddleocr is not installed; falling back to Tesseract OCR")
            _paddle_init_failed = True
            return None

        settings = get_settings()
        lang = settings.PADDLEOCR_LANG.strip() or "ta"
        use_angle = bool(settings.PADDLEOCR_USE_ANGLE_CLS)
        use_gpu = bool(settings.PADDLEOCR_USE_GPU)
        try:
            # PaddleOCR v3.x uses `device` & `use_textline_orientation`; v2.x uses `use_gpu` & `use_angle_cls`.
            try:
                _paddle_instance = PaddleOCR(
                    lang=lang,
                    use_textline_orientation=use_angle,
                    device="gpu" if use_gpu else "cpu",
                )
            except TypeError:
                _paddle_instance = PaddleOCR(
                    lang=lang,
                    use_angle_cls=use_angle,
                    use_gpu=use_gpu,
                    show_log=False,
                )
            return _paddle_instance
        except Exception as exc:
            logger.warning(
                "PaddleOCR initialization failed; falling back to Tesseract OCR",
                extra={"extra_fields": {"error": str(exc)}},
            )
            _paddle_init_failed = True
            return None


def _paddle_reading_lines(boxed: list[tuple[float, float, float, str]]) -> list[str]:
    if not boxed:
        return []
    rows: list[list[tuple[float, float, float, str]]] = []
    for entry in sorted(boxed, key=lambda item: (item[1], item[0])):
        if not rows or abs(entry[1] - rows[-1][0][1]) > min(entry[2], rows[-1][0][2]) * 0.45:
            rows.append([])
        rows[-1].append(entry)
    return [" ".join(entry[3] for entry in sorted(row)) for row in rows]


def _parse_paddle_output(result: Any, *, preserve_lines: bool = False) -> tuple[str, float, bool]:
    """Extract normalized text and 0-100 confidence score from PaddleOCR v3.x or v2.x output."""
    lines: list[str] = []
    confs: list[float] = []

    if not result:
        return "", 0.0, True

    items = result if isinstance(result, list) else [result]
    for page in items:
        if page is None:
            continue
        positioned = []
        unpositioned = []

        def add(text, box):
            if preserve_lines and box is not None and len(box) and hasattr(box[0], "__len__"):
                x = [float(point[0]) for point in box]
                y = [float(point[1]) for point in box]
                positioned.append((min(x), (min(y) + max(y)) / 2, max(1, max(y) - min(y)), text))
            else:
                unpositioned.append(text)

        # PaddleOCR v3.x: dict / OCRResult exposing `rec_texts` and `rec_scores`.
        if isinstance(page, dict) or hasattr(page, "get"):
            rec_texts = page.get("rec_texts")
            rec_scores = page.get("rec_scores")
            rec_texts = [] if rec_texts is None else rec_texts
            rec_scores = [] if rec_scores is None else rec_scores
            polygons = page.get("rec_polys")
            for idx, txt in enumerate(rec_texts):
                t_clean = str(txt).strip()
                if t_clean:
                    add(t_clean, polygons[idx] if polygons is not None and idx < len(polygons) else None)
                    if idx < len(rec_scores):
                        try:
                            score = float(rec_scores[idx])
                            confs.append(score * 100.0 if score <= 1.0 else score)
                        except (TypeError, ValueError):
                            pass
            lines.extend(_paddle_reading_lines(positioned))
            lines.extend(unpositioned)
            continue
        # PaddleOCR v2.x: list of `[box, (text, confidence)]`.
        if isinstance(page, list):
            for entry in page:
                if not isinstance(entry, (list, tuple)) or len(entry) < 2:
                    continue
                rec = entry[1]
                if isinstance(rec, (list, tuple)) and len(rec) >= 1:
                    t_clean = str(rec[0]).strip()
                    if t_clean:
                        add(t_clean, entry[0])
                        if len(rec) >= 2:
                            try:
                                score = float(rec[1])
                                confs.append(score * 100.0 if score <= 1.0 else score)
                            except (TypeError, ValueError):
                                pass

        lines.extend(_paddle_reading_lines(positioned))
        lines.extend(unpositioned)
    text = normalize_and_clean_text(("\n" if preserve_lines else " ").join(lines))
    avg_conf = round(sum(confs) / len(confs), 2) if confs else (0.0 if not text else 80.0)
    low_conf = avg_conf < 65.0 or not text
    return text, avg_conf, low_conf


def _run_paddle_ocr(image: Image.Image, *, preserve_lines: bool = False) -> tuple[str, float | None, bool] | None:
    """Run PaddleOCR on a PIL image. Returns None if unavailable/failed."""
    engine = _get_paddle_ocr()
    if engine is None:
        return None
    try:
        import numpy as np  # type: ignore[import-not-found]

        rgb = image.convert("RGB")
        arr = np.asarray(rgb)
        if hasattr(engine, "predict"):
            raw = engine.predict(arr)
        else:
            raw = engine.ocr(arr, cls=bool(get_settings().PADDLEOCR_USE_ANGLE_CLS))
        return _parse_paddle_output(raw, preserve_lines=preserve_lines)
    except Exception as exc:
        logger.warning(
            "PaddleOCR invocation failed; falling back to Tesseract OCR",
            extra={"extra_fields": {"error": str(exc)}},
        )
        return None


def _run_ocr(image: Image.Image, *, preserve_lines: bool = False, prefer_tamil: bool = False) -> tuple[str, float | None, bool, str]:
    """Run configured OCR engine (PaddleOCR primary, Tesseract automatic fallback)."""
    engine_name = (get_settings().OCR_ENGINE or "paddleocr").strip().lower()
    if engine_name in {"paddleocr", "paddle", "auto"}:
        paddle_res = _run_paddle_ocr(image, preserve_lines=True) if preserve_lines else _run_paddle_ocr(image)
        if paddle_res is not None:
            text, conf, low_flag = paddle_res
            if prefer_tamil and not re.search(r"[\u0b80-\u0bff]", text):
                tamil_text, tamil_conf, tamil_low = _run_tesseract_ocr(image, preserve_lines=preserve_lines)
                if re.search(r"[\u0b80-\u0bff]", tamil_text):
                    return tamil_text, tamil_conf, tamil_low, "TESSERACT_OCR"
            return text, conf, low_flag, "PADDLEOCR"
    text, conf, low_flag = _run_tesseract_ocr(image, preserve_lines=preserve_lines)
    return text, conf, low_flag, "TESSERACT_OCR"


def _run_tesseract_ocr(image: Image.Image, *, preserve_lines: bool = False) -> tuple[str, float | None, bool]:
    """Run Tamil + English Tesseract OCR with preprocessing and confidence scoring."""
    gray = ImageOps.grayscale(image)
    gray = ImageOps.autocontrast(gray)
    try:
        data = pytesseract.image_to_data(
            gray,
            lang="tam+eng",
            output_type=pytesseract.Output.DICT,
            timeout=25,
        )
        words: list[str] = []
        confs: list[float] = []
        previous_line = None
        for index, (txt, conf_raw) in enumerate(zip(data.get("text", []), data.get("conf", []))):
            t_clean = str(txt).strip()
            try:
                conf_val = float(conf_raw)
            except (TypeError, ValueError):
                conf_val = -1.0
            if t_clean:
                if preserve_lines:
                    line = tuple(data[key][index] if key in data else 0 for key in ("page_num", "block_num", "par_num", "line_num"))
                    if previous_line is not None and line != previous_line:
                        words.append("\n")
                    previous_line = line
                words.append(t_clean)
                if conf_val >= 0:
                    confs.append(conf_val)
        text = normalize_and_clean_text(" ".join(words).replace(" \n ", "\n"))
        avg_conf = round(sum(confs) / len(confs), 2) if confs else 0.0
        low_conf = avg_conf < 65.0 or not text
        return text, avg_conf, low_conf
    except Exception as exc:
        logger.warning("Tesseract OCR invocation failed", extra={"extra_fields": {"error": str(exc)}})
        return "", 0.0, True


def extract_document_pages(ext: str, content: bytes) -> list[ExtractedPageData]:
    """Extract pages cleanly from PDF (PyMuPDF + conditional OCR), DOCX, XLSX, CSV, MD/TXT, or images."""
    if ext == "pdf":
        pages: list[ExtractedPageData] = []
        doc = pymupdf.open(stream=content, filetype="pdf")
        try:
            for idx, page in enumerate(doc, start=1):
                raw_text = page.get_text("text") or ""
                cleaned = normalize_and_clean_text(raw_text)
                images = page.get_images(full=False)
                has_images = len(images) > 0
                has_tables = "\t" in raw_text or "|" in raw_text

                # Conditional OCR only when embedded text is deficient
                if len(cleaned) < 40:
                    pix = page.get_pixmap(dpi=200)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    ocr_text, ocr_conf, low_flag, ocr_method = _run_ocr(img)
                    final_text = ocr_text if len(ocr_text) >= len(cleaned) else cleaned
                    pages.append(
                        ExtractedPageData(
                            page_number=idx,
                            text=final_text,
                            extraction_method=ocr_method,
                            ocr_confidence=ocr_conf,
                            low_confidence_flag=low_flag,
                            has_tables=has_tables,
                            has_images=has_images,
                        )
                    )
                else:
                    pages.append(
                        ExtractedPageData(
                            page_number=idx,
                            text=cleaned,
                            extraction_method="PYMUPDF",
                            ocr_confidence=None,
                            low_confidence_flag=False,
                            has_tables=has_tables,
                            has_images=has_images,
                        )
                    )
        finally:
            doc.close()
        return pages

    if ext in ("png", "jpg", "jpeg"):
        img = Image.open(io.BytesIO(content))
        ocr_text, ocr_conf, low_flag, ocr_method = _run_ocr(img)
        return [
            ExtractedPageData(
                page_number=1,
                text=ocr_text,
                extraction_method=ocr_method,
                ocr_confidence=ocr_conf,
                low_confidence_flag=low_flag,
                has_tables=False,
                has_images=True,
            )
        ]

    if ext == "docx":
        document = docx.Document(io.BytesIO(content))
        parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
        has_tables = len(document.tables) > 0
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        cleaned = normalize_and_clean_text("\n\n".join(parts))
        return [
            ExtractedPageData(
                page_number=1,
                text=cleaned,
                extraction_method="PYTHON_DOCX",
                ocr_confidence=None,
                low_confidence_flag=False,
                has_tables=has_tables,
                has_images=False,
            )
        ]

    if ext == "xlsx":
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        pages = []
        try:
            for idx, sheet in enumerate(wb.worksheets, start=1):
                rows = []
                for row in sheet.iter_rows(values_only=True):
                    vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                    if vals:
                        rows.append(" | ".join(vals))
                pages.append(
                    ExtractedPageData(
                        page_number=idx,
                        text=normalize_and_clean_text(f"Sheet: {sheet.title}\n" + "\n".join(rows)),
                        extraction_method="OPENPYXL",
                        ocr_confidence=None,
                        low_confidence_flag=False,
                        has_tables=True,
                        has_images=False,
                    )
                )
        finally:
            wb.close()
        return pages

    # TXT / MD / CSV
    raw = content.decode("utf-8")
    if ext == "csv":
        reader = csv.reader(io.StringIO(raw))
        lines = [" | ".join(cell.strip() for cell in row if cell.strip()) for row in reader]
        cleaned = normalize_and_clean_text("\n".join(l for l in lines if l))
    else:
        cleaned = normalize_and_clean_text(raw)

    return [
        ExtractedPageData(
            page_number=1,
            text=cleaned,
            extraction_method=ext.upper(),
            ocr_confidence=None,
            low_confidence_flag=False,
            has_tables=(ext == "csv"),
            has_images=False,
        )
    ]


def _estimate_tokens(text: str) -> int:
    """Estimate token count conservatively across English words and Tamil script."""
    words = len(text.split())
    char_est = max(1, len(text) // 4)
    return max(words, char_est)


def chunk_extracted_pages(
    pages: list[ExtractedPageData],
    *,
    target_tokens: int | None = None,
    overlap_tokens: int | None = None,
) -> list[GeneratedChunkData]:
    """Chunk extracted pages along headings and paragraph boundaries with page tracking."""
    settings = get_settings()
    max_tokens = target_tokens or settings.KNOWLEDGE_CHUNK_SIZE
    overlap = min(overlap_tokens or settings.KNOWLEDGE_CHUNK_OVERLAP, max_tokens // 2)

    paragraphs: list[tuple[int, str, str | None]] = []
    current_heading: str | None = None
    heading_re = re.compile(r"^(?:#{1,4}\s+|Unit\s+[IVX0-9]+|UNIT\s+[IVX0-9]+|அலகு\s+[0-9IVX]+)", re.IGNORECASE)

    for page in pages:
        if not page.text.strip():
            continue
        for para in page.text.split("\n\n"):
            p = para.strip()
            if not p:
                continue
            if heading_re.match(p) or (len(p) < 100 and p.isupper()):
                current_heading = p[:280]
            paragraphs.append((page.page_number, p, current_heading))

    chunks: list[GeneratedChunkData] = []
    buf_paras: list[tuple[int, str, str | None]] = []
    buf_tokens = 0

    def _flush() -> None:
        nonlocal buf_paras, buf_tokens
        if not buf_paras:
            return
        text_out = "\n\n".join(p[1] for p in buf_paras)
        start_pg = buf_paras[0][0]
        end_pg = buf_paras[-1][0]
        sec_title = next((p[2] for p in reversed(buf_paras) if p[2]), None)
        lang = detect_tamil_or_english(text_out)
        tok = _estimate_tokens(text_out)
        csum = hashlib.sha256(text_out.encode("utf-8")).hexdigest()
        chunks.append(
            GeneratedChunkData(
                chunk_index=len(chunks),
                content=text_out,
                start_page=start_pg,
                end_page=end_pg,
                section_title=sec_title,
                language=lang,
                token_count=tok,
                content_checksum=csum,
            )
        )

        # Retain trailing overlap paragraphs
        if overlap > 0:
            kept: list[tuple[int, str, str | None]] = []
            kept_tok = 0
            for item in reversed(buf_paras):
                itok = _estimate_tokens(item[1])
                if kept_tok + itok > overlap and kept:
                    break
                kept.insert(0, item)
                kept_tok += itok
            buf_paras = kept
            buf_tokens = kept_tok
        else:
            buf_paras = []
            buf_tokens = 0

    for pg, para_text, heading in paragraphs:
        ptok = _estimate_tokens(para_text)
        if buf_paras and (buf_tokens + ptok > max_tokens):
            _flush()
        buf_paras.append((pg, para_text, heading))
        buf_tokens += ptok

    if buf_paras:
        _flush()

    return chunks
