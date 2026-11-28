"""Focused resume layouts and failures using generated documents."""

import io
from types import SimpleNamespace

import docx
import numpy as np
import pytest
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from src.parsers.docx_parser import DOCXParser
from src.parsers.pdf_parser import PDFParser
from src.parsers.section_detector import SectionDetector
from src.similarity.baseline_matcher import BaselineSemanticMatcher
from src.similarity.embedding_matcher import SentenceEmbeddingMatcher


def _text_pdf(lines, page_count=1):
    writer = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    for _ in range(page_count):
        page = writer.add_blank_page(width=612, height=792)
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        stream.set_data(" ".join(f"BT /F1 11 Tf {x} {y} Td ({line}) Tj ET" for x, y, line in lines).encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    result = io.BytesIO()
    writer.write(result)
    return result


@pytest.mark.parametrize("second_column_x", [55, 345])
def test_searchable_pdf_retains_text_from_both_layouts(second_column_x):
    heading_y, body_y = (660, 640) if second_column_x == 55 else (710, 690)
    pdf = _text_pdf([
        (55, 710, "Clinical Experience"), (55, 690, "Documented patient care"),
        (second_column_x, heading_y, "Skills"), (second_column_x, body_y, "Electronic health records"),
    ])
    result = PDFParser().parse_stream(pdf)
    assert result["page_count"] == 1
    assert "Documented patient care" in result["text"]
    assert "Electronic health records" in result["text"]
    assert not result["is_scanned"]


@pytest.mark.parametrize("sidebar_left", [False, True])
def test_pdf_columns_preserve_section_attribution(sidebar_left, monkeypatch):
    main, side = (330, 50) if sidebar_left else (50, 330)
    lines = [
        (50, 730, "Taylor Example"),
        (main, 704, "Work Experience"), (side, 704, "Skills"),
        (main, 686, "Maintained scheduled pipelines."), (side, 686, "Python, SQL and Docker"),
        (main, 668, "Implemented nightly monitoring."), (side, 668, "Education"),
        (main, 650, "Projects"), (side, 650, "BSc Applied Computing"),
        (main, 632, "Built a forecast dashboard."),
    ]
    detector = SectionDetector()
    expected = {
        "contact": "Taylor Example",
        "experience": ["Maintained scheduled pipelines.", "Implemented nightly monitoring."],
        "projects": ["Built a forecast dashboard."],
        "skills": ["Python, SQL and Docker"],
        "education": ["BSc Applied Computing"],
    }
    parsed = detector.split_sections(PDFParser().parse_stream(_text_pdf(lines))["text"])
    assert parsed.pop("contact") == expected.pop("contact")
    assert {key: [line.strip() for line in value.splitlines() if line.strip()]
            for key, value in parsed.items()} == expected
    monkeypatch.setattr(PDFParser, "_order_resume_columns", staticmethod(lambda text: text))
    baseline = detector.split_sections(PDFParser().parse_stream(_text_pdf(lines))["text"])
    assert set(parsed).difference(baseline)


def test_pdf_layout_keeps_single_column_with_right_aligned_dates():
    lines = [
        (50, 710, "Work Experience"),
        (50, 690, "Analyst at Elm"), (360, 690, "2019 - 2022"),
        (50, 670, "Scientist at Vale"), (360, 670, "2022 - 2024"),
        (50, 650, "Clinical Rotations"), (50, 630, "Documented patient care."),
    ]
    parsed = SectionDetector().split_sections(PDFParser().parse_stream(_text_pdf(lines))["text"])
    assert parsed["experience"].index("2019 - 2022") < parsed["experience"].index("Scientist at Vale")
    assert parsed["projects"] == "Documented patient care."


def test_explicit_empty_and_image_only_pdf_warnings():
    empty = PDFParser().parse_stream(_text_pdf([]))
    assert empty["text"] == ""
    assert any("selectable text" in warning for warning in empty["warnings"])

    image_pdf = io.BytesIO()
    Image.new("RGB", (80, 80), color="white").save(image_pdf, format="PDF")
    scanned = PDFParser().parse_stream(image_pdf)
    assert scanned["text"] == ""
    assert scanned["is_scanned"]
    assert any("apply OCR before upload" in warning for warning in scanned["warnings"])


def test_long_searchable_pdf_and_corrupt_documents():
    pdf = _text_pdf([(55, 710, "Maintained electronic health records.")], page_count=10)
    assert PDFParser().parse_stream(pdf)["text"].count("Maintained electronic health records.") == 10
    for parser in (PDFParser(), DOCXParser()):
        with pytest.raises(ValueError):
            parser.parse_stream(io.BytesIO(b"plain text instead of a document"))


def test_docx_table_stays_in_its_section():
    document = docx.Document()
    document.add_heading("Consulting Experience", level=1)
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Analyst"
    table.rows[0].cells[1].text = "2020 - 2022"
    document.add_heading("Selected Coursework", level=1)
    document.add_paragraph("Applied statistics")
    stream = io.BytesIO()
    document.save(stream)
    sections = SectionDetector().split_sections(DOCXParser().parse_stream(stream)["text"])
    assert sections == {"experience": "Analyst | 2020 - 2022", "education": "Applied statistics"}


def test_inline_and_repeated_headings_keep_layout_boundaries():
    text = "Mixed-domain profile\r\n### WORK\u00a0EXPERIENCE\r\n• Managed AP invoices.\r\nSkills: Power BI\r\nSkills： SQL"
    assert SectionDetector().split_sections(text) == {
        "contact": "Mixed-domain profile",
        "experience": "• Managed AP invoices.",
        "skills": "Power BI\n\nSQL",
    }


@pytest.mark.parametrize("invalid", [np.empty((1, 0)), np.array([[np.nan]]), np.array([[0.0]])])
def test_invalid_job_vectors_fall_back_without_entering_cache(monkeypatch, invalid):
    matcher = SentenceEmbeddingMatcher(fallback_enabled=True)
    calls = []

    def encode(chunks, **kwargs):
        calls.append(chunks)
        if len(calls) == 2:
            return np.repeat(invalid, len(chunks), axis=0)
        return np.ones((len(chunks), 1), dtype=np.float32)

    monkeypatch.setattr(matcher, "_model", SimpleNamespace(encode=encode))
    monkeypatch.setattr(matcher, "_get_tokenizer", lambda: None)
    profile = {"headline": "Data Analyst", "experience_summary": "Built forecasts using Python."}
    job = {"title": "Analyst", "required_skills": ["Python"]}

    fallback = matcher.match(profile, job)
    expected = BaselineSemanticMatcher().match(profile, job)
    assert fallback.status == "fallback"
    assert fallback.raw_similarity == expected.raw_similarity
    assert fallback.evidence_breakdown == expected.evidence_breakdown
    assert len(matcher._job_embedding_cache) == 0
    assert matcher.match(profile, job).status == "ok"
    assert len(matcher._job_embedding_cache) > 0
