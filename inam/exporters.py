"""
inam/exporters.py
ஆவண ஏற்றுமதிகள்: Word (.docx), உரை (.txt), அச்சு வடிவம் (.html)

மேம்பாடுகள் (3.7):
- make_txt: UTF-8 BOM (utf-8-sig) + \r\n → Windows Notepad இணக்கத்தன்மை
- make_html: <!DOCTYPE html>, <meta charset="utf-8">, Tamil font fallback
             (Marutham → Noto Sans Tamil → Latha → Vijaya), A4 print CSS,
             தலைப்பு/உடல்/அடிக்குறிப்பு
- make_docx: Marutham/Noto font, A4, heading, paragraph spacing, footer
- export_all(): மூன்று வடிவங்களையும் ஒரே நேரத்தில்
"""

from __future__ import annotations

import html as _html
from io import BytesIO


# ---------------------------------------------------------------------------
# உரை (.txt)
# ---------------------------------------------------------------------------
def make_txt(text: str) -> bytes:
    """
    உரையை UTF-8 BOM-உடன் bytes ஆகத் திருப்பு.
    Windows Notepad / Excel / பழைய தமிழ் எடிட்டர்களில் தமிழ்
    சரியாகக் காட்ட BOM உதவும். \r\n line endings Windows-friendly.
    """
    if text is None:
        text = ""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    return normalized.encode("utf-8-sig")


# ---------------------------------------------------------------------------
# HTML (.html) – அச்சு/PDF வடிவம்
# ---------------------------------------------------------------------------
_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ta">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Tamil:wght@400;600;700&display=swap');

@page {{
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
}}

html, body {{
    font-family: "Marutham", "Noto Sans Tamil", "Latha", "Vijaya", sans-serif;
    font-size: 12pt;
    line-height: 1.75;
    color: #24332d;
    background: #ffffff;
}}

body {{
    max-width: 190mm;
    margin: 0 auto;
    padding: 12mm 10mm;
}}

.doc-title {{
    text-align: center;
    font-size: 14pt;
    font-weight: 700;
    color: #174b3a;
    margin: 0 0 12pt 0;
}}

.doc-body {{
    white-space: pre-wrap;
    word-wrap: break-word;
    text-align: justify;
}}

.doc-footer {{
    margin-top: 18pt;
    padding-top: 6pt;
    border-top: 1px solid #dce6df;
    font-size: 9pt;
    color: #68766f;
    text-align: center;
}}

@media print {{
    body {{ padding: 0; }}
    .no-print {{ display: none; }}
}}

@media (max-width: 720px) {{
    html, body {{ font-size: 11pt; }}
    body {{ padding: 8mm 6mm; }}
}}
</style>
</head>
<body>
    <div class="doc-title">{title}</div>
    <div class="doc-body">{body}</div>
    <div class="doc-footer">இனம் – தமிழ் அலுவல் உதவி · Inam Tamil Official Assistant</div>
</body>
</html>
"""


def _infer_title(text: str) -> str:
    """உரையின் முதல் வரியைத் தலைப்பாகப் பயன்படுத்து."""
    for line in (text or "").splitlines():
        stripped = line.strip()
        if stripped:
            return stripped[:80]
    return "இனம் ஆவணம்"


def make_html(text: str, title: str | None = None) -> bytes:
    """
    உரையை அச்சு/PDF-க்கு ஏற்ற HTML ஆகத் திருப்பு.
    தமிழ் எழுத்துரு fallback + A4 page CSS.
    """
    if text is None:
        text = ""
    safe_title = _html.escape(title or _infer_title(text))
    safe_body = _html.escape(text)
    html_str = _HTML_TEMPLATE.format(title=safe_title, body=safe_body)
    return html_str.encode("utf-8")


# ---------------------------------------------------------------------------
# Word (.docx)
# ---------------------------------------------------------------------------
def make_docx(text: str, title: str | None = None) -> bytes:
    """
    உரையை Word (.docx) ஆகத் திருப்பு.
    - A4 பக்கம், 2.0 செ.மீ. விளிம்பு
    - Marutham / Noto Sans Tamil எழுத்துரு
    - தலைப்பு, உடல், இடைவெளி, footer
    """
    try:
        from docx import Document
        from docx.shared import Pt, Cm, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "python-docx நிறுவப்படவில்லை. `pip install python-docx` இயக்கவும்."
        ) from exc

    if text is None:
        text = ""

    doc = Document()

    # A4 page setup
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)

    # Default style – Tamil font
    style = doc.styles["Normal"]
    style.font.name = "Marutham"
    style.font.size = Pt(11)
    try:
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = rpr.makeelement(qn("w:rFonts"), {})
            rpr.append(rfonts)
        rfonts.set(qn("w:eastAsia"), "Noto Sans Tamil")
        rfonts.set(qn("w:cs"), "Noto Sans Tamil")
    except Exception:
        pass

    # Document title
    doc_title = title or _infer_title(text)
    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run(doc_title)
    title_run.bold = True
    title_run.font.size = Pt(14)
    title_run.font.name = "Marutham"
    try:
        title_run.font.color.rgb = RGBColor(0x17, 0x4B, 0x3A)
    except Exception:
        pass

    # Body
    lines = text.splitlines() or [""]
    for line in lines:
        para = doc.add_paragraph()
        para.paragraph_format.space_after = Pt(4)
        para.paragraph_format.line_spacing = 1.5
        run = para.add_run(line)
        run.font.name = "Marutham"
        run.font.size = Pt(11)

    # Footer
    footer_para = doc.add_paragraph()
    footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer_para.add_run(
        "இனம் – தமிழ் அலுவல் உதவி · Inam Tamil Official Assistant"
    )
    footer_run.italic = True
    footer_run.font.size = Pt(9)

    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Convenience
# ---------------------------------------------------------------------------
def export_all(text: str, base_name: str = "inam-document") -> dict[str, tuple[bytes, str, str]]:
    """மூன்று வடிவங்களையும் ஒரே நேரத்தில் திருப்பு."""
    return {
        "docx": (
            make_docx(text),
            f"{base_name}.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        "txt": (make_txt(text), f"{base_name}.txt", "text/plain; charset=utf-8"),
        "html": (make_html(text), f"{base_name}.html", "text/html; charset=utf-8"),
    }


__all__ = ["make_txt", "make_html", "make_docx", "export_all"]
