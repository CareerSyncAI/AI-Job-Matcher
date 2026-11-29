"""Layout-Aware PDF Parser for CareerSync AI.

Extracts continuous, normalized text streams and tables from PDF documents
with dual-engine fallback (pdfplumber -> pypdf) for maximum resilience.
"""

from __future__ import annotations

import io
import os
import re
from collections import Counter
from typing import Any

from src.parsers.section_detector import resolve_section_heading

_COLUMN_GUTTER = re.compile(r"(?<=\S) {6,}(?=\S)")

try:
    import pypdf
    HAS_PYPDF = True
except ImportError:
    pypdf = None  # pyright: ignore[reportConstantRedefinition]
    HAS_PYPDF = False

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    pdfplumber = None  # pyright: ignore[reportConstantRedefinition]
    HAS_PDFPLUMBER = False


class PDFPageLimitExceeded(ValueError):
    """Raised when PDF exceeds allowable page count."""

    def __init__(self, page_count: int, max_pages: int):
        super().__init__(f"Document contains {page_count} pages, which exceeds the limit of {max_pages} pages.")
        self.page_count = page_count
        self.max_pages = max_pages


class PDFParser:
    """Extracts text and layout elements from PDF binary streams."""

    def __init__(self, max_pages: int | None = None):
        if max_pages is not None:
            self.max_pages = max_pages
        else:
            self.max_pages = int(os.getenv("MAX_PDF_PAGES", os.getenv("CAREERSYNC_MAX_PDF_PAGES", "15")))
        if HAS_PDFPLUMBER:
            self.engine = "pdfplumber"
        elif HAS_PYPDF:
            self.engine = "pypdf"
        else:
            self.engine = "none"

    def parse_stream(self, stream: io.BytesIO) -> dict[str, Any]:
        """Extract clean text, page count, and diagnostic metadata from a PDF stream."""
        warnings: list[str] = []
        extracted_pages: list[str] = []
        has_images = False
        engine_used = self.engine

        if HAS_PDFPLUMBER and pdfplumber is not None:
            try:
                stream.seek(0)
                with pdfplumber.open(stream) as pdf:
                    page_count = len(pdf.pages)
                    if page_count > self.max_pages:
                        raise PDFPageLimitExceeded(page_count, self.max_pages)
                    if page_count == 0:
                        warnings.append("Document contains 0 pages.")
                    for p_num, page in enumerate(pdf.pages, start=1):
                        if getattr(page, "images", None) and len(page.images) > 0:
                            has_images = True
                        # Extract text using layout preservation
                        text = page.extract_text(layout=True)
                        if text:
                            text = self._order_resume_columns(text)
                        if not text:
                            # Fallback without strict layout
                            text = page.extract_text() or ""
                        if not text.strip():
                            warnings.append(f"Page {p_num} returned empty text stream (may be scanned image).")
                        extracted_pages.append(text)
            except PDFPageLimitExceeded:
                raise
            except Exception as plumber_err:
                warnings.append(f"pdfplumber error ({plumber_err!s}), attempting pypdf fallback.")
                extracted_pages = []

        # Fallback to pypdf if pdfplumber was unavailable or failed
        if not extracted_pages:
            if not HAS_PYPDF or pypdf is None:
                raise ValueError("Neither pdfplumber nor pypdf is installed to extract PDF text.")
            try:
                stream.seek(0)
                engine_used = "pypdf"
                reader = pypdf.PdfReader(stream)
                page_count = len(reader.pages)
                if page_count > self.max_pages:
                    raise PDFPageLimitExceeded(page_count, self.max_pages)
                for _p_num, page in enumerate(reader.pages, start=1):
                    if getattr(page, "images", None) and len(page.images) > 0:
                        has_images = True
                    p_text = page.extract_text() or ""
                    extracted_pages.append(p_text)
            except PDFPageLimitExceeded:
                raise
            except Exception as pypdf_err:
                raise ValueError(f"Failed to extract PDF text with both engines: {pypdf_err!s}") from pypdf_err

        # Normalize extracted text
        full_raw_text = "\n\n".join(extracted_pages)
        normalized_text = self._normalize_text(full_raw_text)

        is_scanned = bool(len(extracted_pages) > 0 and has_images and not normalized_text.strip())
        if is_scanned:
            warnings.append("This scanned PDF has no extractable text. Upload a searchable PDF or DOCX, or apply OCR before upload.")
        elif not normalized_text:
            warnings.append("The PDF has no extractable text. Upload a PDF with selectable text or a DOCX.")

        return {
            "text": normalized_text,
            "page_count": len(extracted_pages),
            "engine_used": engine_used,
            "warnings": warnings,
            "char_count": len(normalized_text),
            "is_scanned": is_scanned,
        }

    @staticmethod
    def _order_resume_columns(text: str) -> str:
        """Read stable, independently headed columns in the pdfplumber text grid."""
        lines = [line.rstrip() for line in text.splitlines()]
        starts = Counter(match.end() for line in lines for match in _COLUMN_GUTTER.finditer(line))
        if not starts:
            return text
        boundary, observations = starts.most_common(1)[0]
        if observations < 2:
            return text

        left, right = [], []
        for line in lines:
            if len(line) <= boundary:
                left.append(line)
                continue
            # A paragraph crossing the proposed gutter makes page order ambiguous.
            if line[boundary - 6:boundary].strip():
                return text
            left_text, right_text = line[:boundary].rstrip(), line[boundary:].strip()
            if left_text.strip():
                left.append(left_text)
            if right_text:
                right.append(right_text)

        for column in (left, right):
            nonempty = [line for line in column if line.strip()]
            if len(nonempty) < 2 or not any(
                resolve_section_heading(line.split(":", 1)[0].split("：", 1)[0])
                for line in nonempty
            ):
                return text
        return "\n".join([*left, "", *right])

    def _normalize_text(self, text: str) -> str:
        """Cleans multi-byte quotes, ligatures, and uneven whitespace."""
        # Replace common Unicode ligatures
        text = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("’", "'").replace("“", '"').replace("”", '"')
        # Replace non-breaking spaces
        text = text.replace("\xa0", " ")
        # De-hyphenate line wraps across lines (e.g. "experi-\nence" -> "experience")
        text = re.sub(r"(\b[A-Za-z]{2,})-\s*\n\s*([A-Za-z]{2,}\b)", r"\1\2", text)
        # Collapse excessive blank lines
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
