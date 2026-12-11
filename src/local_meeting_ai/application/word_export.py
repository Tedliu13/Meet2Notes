"""Native WordprocessingML exports; never HTML disguised as a Word file."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from markdown_it import MarkdownIt

WORD_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
FONT = "Microsoft JhengHei"


def _inline(paragraph: Any, tokens: list[Any]) -> None:
    bold = italic = False
    link: str | None = None
    for token in tokens:
        kind = token.type
        if kind in {"strong_open", "strong_close"}:
            bold = kind == "strong_open"
        elif kind in {"em_open", "em_close"}:
            italic = kind == "em_open"
        elif kind == "link_open":
            target = token.attrGet("href") or ""
            link = (
                target if target.split(":", 1)[0].lower() in {"http", "https", "mailto"} else None
            )
        elif kind == "link_close":
            link = None
        elif kind in {"softbreak", "hardbreak"}:
            paragraph.add_run().add_break()
        elif kind in {"text", "code_inline", "image", "html_inline"}:
            # Images remain alt text. Export never fetches external resources.
            run = paragraph.add_run(token.content)
            run.bold, run.italic = bold, italic
            if link:
                hyperlink = OxmlElement("w:hyperlink")
                hyperlink.set(
                    qn("r:id"),
                    paragraph.part.relate_to(
                        link,
                        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                        is_external=True,
                    ),
                )
                paragraph._p.append(hyperlink)
                hyperlink.append(run._r)


def _numbering(document: Any, ordered: bool, start: int) -> int:
    numbering = document.part.numbering_part.element
    abstract_ids = [
        int(node.get(qn("w:abstractNumId"))) for node in numbering.findall(qn("w:abstractNum"))
    ]
    abstract_id = max(abstract_ids, default=-1) + 1
    abstract = OxmlElement("w:abstractNum")
    abstract.set(qn("w:abstractNumId"), str(abstract_id))
    for level in range(9):
        node = OxmlElement("w:lvl")
        node.set(qn("w:ilvl"), str(level))
        for name, value in (
            ("start", str(start)),
            ("numFmt", "decimal" if ordered else "bullet"),
            ("lvlText", f"%{level + 1}." if ordered else "\u2022"),
        ):
            child = OxmlElement(f"w:{name}")
            child.set(qn("w:val"), value)
            node.append(child)
        abstract.append(node)
    numbering.append(abstract)
    num_ids = [int(node.get(qn("w:numId"))) for node in numbering.findall(qn("w:num"))]
    num_id = max(num_ids, default=0) + 1
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), str(num_id))
    reference = OxmlElement("w:abstractNumId")
    reference.set(qn("w:val"), str(abstract_id))
    num.append(reference)
    numbering.append(num)
    return num_id


def _table(document: Any, tokens: list[Any]) -> None:
    rows: list[list[list[Any]]] = []
    for token in tokens:
        if token.type == "tr_open":
            rows.append([])
        elif token.type in {"th_open", "td_open"}:
            rows[-1].append([])
        elif token.type == "inline" and rows and rows[-1]:
            rows[-1][-1] = token.children or []
    if not rows:
        return
    table = document.add_table(rows=0, cols=max(map(len, rows)))
    table.style = "Table Grid"
    for index, cells in enumerate(rows):
        row = table.add_row()
        for cell, content in zip(row.cells, cells, strict=False):
            _inline(cell.paragraphs[0], content)
            if index == 0:
                for run in cell.paragraphs[0].runs:
                    run.bold = True
        if index == 0:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def export_docx(title: str, content: str, *, markdown: bool = True) -> bytes:
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.top_margin = section.bottom_margin = Mm(22)
    section.left_margin = section.right_margin = Mm(22)
    for style in document.styles:
        if style.type in {1, 2}:
            style.font.name = FONT
            fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
            for attribute in ("ascii", "hAnsi", "eastAsia", "cs"):
                fonts.set(qn(f"w:{attribute}"), FONT)
    normal = document.styles["Normal"]
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_after = Pt(6)
    document.core_properties.title = title
    document.add_heading(title, level=0)
    if not markdown:
        for line in content.replace("\r\n", "\n").split("\n"):
            document.add_paragraph(line)
    else:
        tokens = MarkdownIt("commonmark", {"html": False}).enable("table").parse(content)
        lists: list[dict[str, Any]] = []
        paragraph: Any = None
        index = 0
        while index < len(tokens):
            token = tokens[index]
            kind = token.type
            if kind == "table_open":
                end = next(
                    i for i in range(index + 1, len(tokens)) if tokens[i].type == "table_close"
                )
                _table(document, tokens[index:end])
                index = end
            elif kind in {"bullet_list_open", "ordered_list_open"}:
                lists.append(
                    {
                        "id": _numbering(
                            document, kind == "ordered_list_open", int(token.attrGet("start") or 1)
                        ),
                        "first": False,
                    }
                )
            elif kind in {"bullet_list_close", "ordered_list_close"}:
                lists.pop()
            elif kind == "list_item_open":
                lists[-1]["first"] = True
            elif kind == "heading_open":
                paragraph = document.add_heading(level=int(token.tag[1]))
            elif kind == "paragraph_open":
                paragraph = document.add_paragraph()
                if lists:
                    paragraph.paragraph_format.left_indent = Mm(6 * min(len(lists), 9))
                    if lists[-1]["first"]:
                        paragraph.paragraph_format.first_line_indent = Mm(-4)
                        num = paragraph._p.get_or_add_pPr().get_or_add_numPr()
                        num.get_or_add_numId().val = lists[-1]["id"]
                        num.get_or_add_ilvl().val = min(len(lists) - 1, 8)
                        lists[-1]["first"] = False
            elif kind == "inline":
                if paragraph is not None:
                    _inline(paragraph, token.children or [])
            elif kind in {"fence", "code_block"}:
                document.add_paragraph(token.content.rstrip("\n"))
            elif kind in {"paragraph_close", "heading_close"}:
                paragraph = None
            index += 1
    output = BytesIO()
    document.save(output)
    return output.getvalue()
