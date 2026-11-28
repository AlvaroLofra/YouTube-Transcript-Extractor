"""
Generador de documentos Word (.docx) en formato Office Open XML (OOXML) sin dependencias externas.
Crea un documento limpio con título, bloque de metadatos, encabezados de capítulo (Heading 2,
compatibles con el Panel de Navegación de Word/LibreOffice) y párrafos listos para leer o estudiar.
"""

import io
import re
import zipfile
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from formatos import (
    Chapter,
    Snippet,
    _durations,
    format_timestamp,
    group_paragraphs,
    reading_sections,
    split_sections,
    video_url,
)

# XML 1.0 no admite caracteres de control salvo tab, LF y CR
_XML_ILLEGAL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml"
            ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml"
            ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
"""

_ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
                Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
                Target="word/document.xml"/>
</Relationships>
"""

_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
                Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
                Target="styles.xml"/>
</Relationships>
"""

_STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
        <w:sz w:val="22"/>
        <w:szCs w:val="22"/>
        <w:color w:val="17212B"/>
      </w:rPr>
    </w:rPrDefault>
    <w:pPrDefault>
      <w:pPr>
        <w:spacing w:after="140" w:line="276" w:lineRule="auto"/>
      </w:pPr>
    </w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:pPr>
      <w:keepNext/>
      <w:spacing w:before="120" w:after="160"/>
      <w:outlineLvl w:val="0"/>
    </w:pPr>
    <w:rPr>
      <w:b/>
      <w:color w:val="B3261E"/>
      <w:sz w:val="36"/>
      <w:szCs w:val="36"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:pPr>
      <w:keepNext/>
      <w:spacing w:before="280" w:after="100"/>
      <w:outlineLvl w:val="1"/>
    </w:pPr>
    <w:rPr>
      <w:b/>
      <w:color w:val="17212B"/>
      <w:sz w:val="28"/>
      <w:szCs w:val="28"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Meta">
    <w:name w:val="Meta"/>
    <w:basedOn w:val="Normal"/>
    <w:pPr>
      <w:spacing w:after="60" w:line="240" w:lineRule="auto"/>
    </w:pPr>
    <w:rPr>
      <w:color w:val="5B6977"/>
      <w:sz w:val="20"/>
      <w:szCs w:val="20"/>
    </w:rPr>
  </w:style>
</w:styles>
"""


def _xml_text(value: str) -> str:
    return escape(_XML_ILLEGAL_RE.sub("", str(value or "")))


def _p(text: str, style: str = "Normal", bold_prefix: str = "") -> str:
    runs = []
    if bold_prefix:
        runs.append(
            f'<w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">{_xml_text(bold_prefix)}</w:t></w:r>'
        )
    runs.append(f'<w:r><w:t xml:space="preserve">{_xml_text(text)}</w:t></w:r>')
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style != "Normal" else ""
    return f"<w:p>{ppr}{''.join(runs)}</w:p>"


def _rule() -> str:
    return (
        "<w:p><w:pPr>"
        '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="6" w:color="D5DCE4"/></w:pBdr>'
        '<w:spacing w:before="80" w:after="200"/>'
        "</w:pPr></w:p>"
    )


def build_docx(
    snippets: List[Snippet],
    metadata: Dict[str, Any],
    video_id: str,
    lang_desc: str,
    chapters: Optional[List[Chapter]] = None,
) -> bytes:
    """Construye un archivo .docx válido en bytes a partir de los segmentos y capítulos."""
    total, has_hours = _durations(snippets, metadata)
    ts = lambda sec: format_timestamp(sec, force_hours=has_hours)  # noqa: E731
    reading = reading_sections(split_sections(snippets, chapters))

    blocks: List[str] = [_p(metadata["title"], style="Heading1")]
    meta_rows = [
        ("Canal / Autor: ", metadata["author"]),
        ("URL del vídeo: ", video_url(video_id)),
        ("Idioma: ", lang_desc),
    ]
    if metadata.get("upload_date"):
        meta_rows.append(("Fecha de subida: ", str(metadata["upload_date"])))
    duration_label = "Duración: " if metadata.get("duration_seconds") else "Duración aproximada: "
    meta_rows.append((duration_label, ts(total)))
    if chapters:
        meta_rows.append(("Capítulos: ", str(len(chapters))))
    for label, val in meta_rows:
        blocks.append(_p(val, style="Meta", bold_prefix=label))
    blocks.append(_rule())

    for chapter, group in reading:
        if chapter:
            blocks.append(_p(f"[{ts(chapter['start'])}] {chapter['title']}", style="Heading2"))
        for _, text in group_paragraphs(group):
            blocks.append(_p(text))

    body_xml = "".join(blocks)
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n'
        "  <w:body>\n"
        f"    {body_xml}\n"
        '    <w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>\n'
        "  </w:body>\n"
        "</w:document>\n"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES)
        zf.writestr("_rels/.rels", _ROOT_RELS)
        zf.writestr("word/_rels/document.xml.rels", _DOC_RELS)
        zf.writestr("word/styles.xml", _STYLES_XML)
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()
