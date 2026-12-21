#!/usr/bin/env python3
"""
Build the Simon Says V3 Technical Report (.docx) in the classic King Faisal
University (CCSIT) academic style: white cover page with official KFU logo,
Roman-numeral front matter (Abstract, live TOC, List of Acronyms), pure-black
Times New Roman typography, booktabs tables, muted technical figures, and
clean horizontal-ruled code listings in Appendices A–D.
"""
from __future__ import annotations

from pathlib import Path
import re
import textwrap
from typing import List, Sequence

import docx
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path(__file__).resolve().parent / "assets"
OUT_DOCX_LOCAL = Path(__file__).resolve().parent / "Simon_Says_8086_V3_Report.docx"
GITHUB_URL = "https://github.com/vznkr/simon-says-8086-esp32"

C_BLACK = RGBColor(0x00, 0x00, 0x00)
C_INK = RGBColor(0x1F, 0x29, 0x37)
C_GRAY = RGBColor(0x6B, 0x72, 0x80)
INLINE_TOKEN_RE = re.compile(r"(`[^`]+`|https?://[^\s,;)<>]+)")


# ------------------------------------------------------------------ XML helpers


def set_page_number_format(section, fmt: str = "decimal", start: int = 1) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    el = OxmlElement("w:pgNumType")
    el.set(qn("w:fmt"), fmt)
    el.set(qn("w:start"), str(start))
    sectPr.append(el)


def add_field(para, instr: str, font_name: str = "Times New Roman", size: float = 10.0) -> None:
    r = para.add_run()
    r.font.name = font_name
    r.font.size = Pt(size)
    r.font.color.rgb = C_BLACK
    r._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w")))
    r._r.append(parse_xml(r'<w:instrText %s xml:space="preserve"> %s </w:instrText>' % (nsdecls("w"), instr)))
    r._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w")))
    r._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w")))


def set_para_border(para, top: bool = False, bottom: bool = False, sz: str = "6", color: str = "000000") -> None:
    pPr = para._p.get_or_add_pPr()
    parts = [f'<w:pBdr {nsdecls("w")}>']
    if top:
        parts.append(f'<w:top w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>')
    if bottom:
        parts.append(f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>')
    parts.append("</w:pBdr>")
    pPr.append(parse_xml("".join(parts)))


def configure_running_hf(section, page_width_in: float = 6.5) -> None:
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False

    hp = section.header.paragraphs[0]
    ht = section.header.add_table(rows=1, cols=2, width=Inches(page_width_in))
    ht.alignment = WD_TABLE_ALIGNMENT.CENTER
    ht.autofit = False
    ht._tbl.tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:left w:val="none"/><w:right w:val="none"/>'
            '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            "</w:tblBorders>"
        )
    )
    hp._p.addprevious(ht._tbl)

    c0, c1 = ht.rows[0].cells
    c0.width, c1.width = Inches(2.75), Inches(page_width_in - 2.75)
    set_cell_margins(c0, top=0, bottom=36, left=0, right=0)
    set_cell_margins(c1, top=0, bottom=36, left=0, right=0)

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(0)
    r1 = p0.add_run("CCSIT, King Faisal University")
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(9.5)
    r1.font.color.rgb = C_BLACK

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    r2 = p1.add_run("Simon Says: 8086-Based Interactive Memory Game")
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(9.5)
    r2.font.italic = True
    r2.font.color.rgb = C_BLACK

    # Keep the mandatory trailing header paragraph compact as breathing room below the rule
    hp.paragraph_format.space_before = Pt(0)
    hp.paragraph_format.space_after = Pt(4)
    hp.paragraph_format.line_spacing = Pt(2)
    rbuf = hp.add_run("")
    rbuf.font.size = Pt(2)

    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(4)
    fp.paragraph_format.space_after = Pt(0)
    add_field(fp, "PAGE", "Times New Roman", 10.0)


def ensure_toc_styles(doc: docx.Document) -> None:
    """Define compact Times New Roman TOC 1 / TOC 2 styles so front matter fits on page i."""
    styles_el = doc.styles.element
    toc_defs = [
        (
            "TOC1", "toc 1",
            '<w:spacing w:before="30" w:after="14" w:line="235" w:lineRule="auto"/>',
            '<w:b/><w:sz w:val="19"/><w:szCs w:val="19"/>',
        ),
        (
            "TOC2", "toc 2",
            '<w:spacing w:before="0" w:after="10" w:line="235" w:lineRule="auto"/><w:ind w:left="300"/>',
            '<w:sz w:val="18"/><w:szCs w:val="18"/>',
        ),
    ]
    for style_id, name_val, ppr_inner, rpr_inner in toc_defs:
        if styles_el.xpath(f'./w:style[@w:styleId="{style_id}"]'):
            continue
        styles_el.append(
            parse_xml(
                f'<w:style {nsdecls("w")} w:type="paragraph" w:styleId="{style_id}">'
                f'<w:name w:val="{name_val}"/>'
                '<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:autoRedefine/>'
                f"<w:pPr>{ppr_inner}</w:pPr>"
                "<w:rPr>"
                '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
                f'<w:color w:val="000000"/>{rpr_inner}'
                "</w:rPr>"
                "</w:style>"
            )
        )


def set_cell_margins(cell, top=55, bottom=55, left=75, right=75) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        n = OxmlElement(f"w:{side}")
        n.set(qn("w:w"), str(val))
        n.set(qn("w:type"), "dxa")
        tcMar.append(n)
    tcPr.append(tcMar)


def set_row_cant_split(row) -> None:
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def set_booktabs_borders(table) -> None:
    """Classic LaTeX booktabs: heavy top/bottom rules, thin header midrule, zero vertical lines."""
    tblPr = table._tbl.tblPr
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
            '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
            '<w:left w:val="none"/><w:right w:val="none"/>'
            '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    )
    for cell in table.rows[0].cells:
        cell._tc.get_or_add_tcPr().append(
            parse_xml(
                f'<w:tcBorders {nsdecls("w")}>'
                '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                "</w:tcBorders>"
            )
        )


def set_borderless(table) -> None:
    table._tbl.tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:bottom w:val="none"/>'
            '<w:left w:val="none"/><w:right w:val="none"/>'
            '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    )


def add_hyperlink(
    para, url: str, label: str | None = None, size: float = 10.5, color_hex: str = "1F4E79"
) -> None:
    r_id = para.part.relate_to(url, RT.HYPERLINK, is_external=True)
    hl = OxmlElement("w:hyperlink")
    hl.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rFonts.set(qn(attr), "Times New Roman")
    rPr.append(rFonts)
    c = OxmlElement("w:color")
    c.set(qn("w:val"), color_hex)
    rPr.append(c)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)
    sz_val = str(int(round(size * 2)))
    for tag in ("w:sz", "w:szCs"):
        el = OxmlElement(tag)
        el.set(qn("w:val"), sz_val)
        rPr.append(el)
    run.append(rPr)
    t = OxmlElement("w:t")
    t.text = label or url
    run.append(t)
    hl.append(run)
    para._p.append(hl)


def add_rich_runs(para, text: str, size: float = 10.5, bold: bool = False) -> None:
    for part in INLINE_TOKEN_RE.split(text):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) >= 2:
            r = para.add_run(part[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(size - 1.3)
            r.font.bold = bold
            r.font.color.rgb = C_INK
        elif part.startswith(("http://", "https://")):
            url = part.rstrip(".:")
            trail = part[len(url):]
            add_hyperlink(para, url, url, size=size)
            if trail:
                rt = para.add_run(trail)
                rt.font.name = "Times New Roman"
                rt.font.size = Pt(size)
                rt.font.color.rgb = C_BLACK
        else:
            r = para.add_run(part)
            r.font.name = "Times New Roman"
            r.font.size = Pt(size)
            r.font.bold = bold
            r.font.color.rgb = C_BLACK


# ------------------------------------------------------------------ Typography helpers


def add_h1(doc: docx.Document, text: str, page_break: bool = False) -> None:
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.page_break_before = page_break
    p.paragraph_format.space_before = Pt(0 if page_break else 11)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(13.5)
    r.font.bold = True
    r.font.color.rgb = C_BLACK


def add_h2(doc: docx.Document, text: str) -> None:
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.0)
    r.font.bold = True
    r.font.color.rgb = C_BLACK


def add_para(doc: docx.Document, text: str, indent: bool = True, space_after: float = 4.5) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Inches(0.25 if indent else 0.0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    add_rich_runs(p, text, size=10.5)


def add_bullets(
    doc: docx.Document,
    items: Sequence[tuple],
    numbered: bool = False,
    plain: bool = False,
) -> None:
    for idx, (lead, body) in enumerate(items, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.32)
        p.paragraph_format.first_line_indent = Inches(-0.18 if not plain else -0.32)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2.8)
        p.paragraph_format.line_spacing = 1.13
        if not plain:
            prefix = f"{idx}. " if numbered else "•  "
            rp = p.add_run(prefix)
            rp.font.name = "Times New Roman"
            rp.font.size = Pt(10.2)
            rp.font.bold = numbered
            rp.font.color.rgb = C_BLACK
        if lead:
            add_rich_runs(p, lead, size=10.2, bold=True)
        add_rich_runs(p, body, size=10.2)


def add_booktabs_table(
    doc: docx.Document,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    widths: Sequence[float],
    caption: str,
) -> None:
    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pc.paragraph_format.space_before = Pt(6)
    pc.paragraph_format.space_after = Pt(3)
    pc.paragraph_format.keep_with_next = True
    rc = pc.add_run(caption)
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(9.5)
    rc.font.color.rgb = C_BLACK

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_booktabs_borders(tbl)

    hdr = tbl.rows[0]
    set_row_header(hdr)
    set_row_cant_split(hdr)
    for j, htxt in enumerate(headers):
        c = hdr.cells[j]
        c.width = Inches(widths[j])
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c, top=55, bottom=55, left=60, right=60)
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(htxt)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.3)
        r.font.bold = True
        r.font.color.rgb = C_BLACK

    for i, row_vals in enumerate(rows):
        row = tbl.rows[i + 1]
        set_row_cant_split(row)
        for j, val in enumerate(row_vals):
            c = row.cells[j]
            c.width = Inches(widths[j])
            c.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_margins(c, top=36, bottom=36, left=60, right=60)
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            add_rich_runs(p, val, size=9.2)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_figure(doc: docx.Document, img_path: Path, width_in: float, caption: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(img_path), width=Inches(width_in))

    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pc.paragraph_format.space_before = Pt(0)
    pc.paragraph_format.space_after = Pt(7)
    rc = pc.add_run(caption)
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(9.3)
    rc.font.color.rgb = C_BLACK


def add_cmd_block(doc: docx.Document, lines: Sequence[str]) -> None:
    for idx, ln in enumerate(lines):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.15)
        p.paragraph_format.space_before = Pt(3 if idx == 0 else 0)
        p.paragraph_format.space_after = Pt(5 if idx == len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = Pt(10.0)
        if idx == 0:
            set_para_border(p, top=True, sz="4", color="64748B")
        if idx == len(lines) - 1:
            set_para_border(p, bottom=True, sz="4", color="64748B")
        r = p.add_run(ln)
        r.font.name = "Consolas"
        r.font.size = Pt(8.3)
        r.font.color.rgb = C_INK


def add_code_listing(
    doc: docx.Document,
    listing_label: str,
    file_path: Path,
    max_cols: int = 96,
) -> None:
    """Clean white academic code listing with top/bottom thin black rules and muted line numbers."""
    pc = doc.add_paragraph()
    pc.paragraph_format.space_before = Pt(4)
    pc.paragraph_format.space_after = Pt(2.5)
    pc.paragraph_format.keep_with_next = True
    rc = pc.add_run(listing_label)
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(9.5)
    rc.font.bold = True
    rc.font.color.rgb = C_BLACK

    raw_lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
    entries: List[tuple] = []
    for idx, raw in enumerate(raw_lines, 1):
        exp = raw.expandtabs(4)
        if len(exp) <= max_cols:
            entries.append((f"{idx:3d}", exp))
        else:
            chunks = textwrap.wrap(
                exp, width=max_cols, replace_whitespace=False,
                drop_whitespace=False, break_long_words=True, break_on_hyphens=False,
            )
            for k, ch in enumerate(chunks):
                entries.append((f"{idx:3d}" if k == 0 else "   ", ch))

    last = len(entries) - 1
    for i, (num_str, code_str) in enumerate(entries):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0 if i < last else 6)
        p.paragraph_format.line_spacing = Pt(7.9)
        if i == 0:
            set_para_border(p, top=True, sz="6", color="000000")
        elif i == last:
            set_para_border(p, bottom=True, sz="6", color="000000")
        rn = p.add_run(num_str + "  ")
        rn.font.name = "Consolas"
        rn.font.size = Pt(6.9)
        rn.font.color.rgb = C_GRAY
        rc2 = p.add_run(code_str)
        rc2.font.name = "Consolas"
        rc2.font.size = Pt(7.1)
        rc2.font.color.rgb = C_BLACK


# ------------------------------------------------------------------ Document


def build_report() -> None:
    doc = docx.Document()

    # Base Normal style matching reference KFU CCSIT docx
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = C_BLACK

    for hname, hsz in (("Heading 1", 13.5), ("Heading 2", 11.0)):
        st = doc.styles[hname]
        st.font.name = "Times New Roman"
        st.font.size = Pt(hsz)
        st.font.bold = True
        st.font.color.rgb = C_BLACK
    ensure_toc_styles(doc)

    # ---------------- SECTION 1: COVER PAGE (exact match to reference PDF)
    s1 = doc.sections[0]
    s1.page_width, s1.page_height = Inches(8.5), Inches(11.0)
    s1.top_margin, s1.bottom_margin = Inches(0.85), Inches(0.85)
    s1.left_margin, s1.right_margin = Inches(1.0), Inches(1.0)

    def center_line(text: str, size: float, bold: bool = False, italic: bool = False,
                    before: float = 0, after: float = 3, color: RGBColor = C_BLACK) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.color.rgb = color

    plogo = doc.add_paragraph()
    plogo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    plogo.paragraph_format.space_before = Pt(4)
    plogo.paragraph_format.space_after = Pt(24)
    plogo.add_run().add_picture(str(ASSETS / "ref_extracted" / "image1.jpeg"), width=Inches(2.85))

    center_line("Kingdom of Saudi Arabia", 12.5, bold=True, after=4)
    center_line("Ministry of Education", 12.5, bold=True, after=4)
    center_line("King Faisal University", 12.5, bold=True, after=4)
    center_line("College of Computer Sciences & Information Technology", 11.5, bold=True, after=36)

    center_line("Simon Says: 8086-Based Interactive Memory Game", 18.0, bold=True, after=10)
    center_line("Course Project Report: Computer Peripherals and Interfacing (0923-412)", 11.5, after=4)
    center_line("CRN: 68488  |  Term: 144810", 10.5, color=C_INK, after=16)

    center_line("A laboratory project submitted", 10.5, italic=True, after=2)
    center_line("in partial fulfillment of the requirements for the course", 10.5, italic=True, after=2)
    center_line("Computer Peripherals and Interfacing (0923-412)", 10.5, italic=True, after=28)

    center_line("Prepared by", 11.0, bold=True, after=8)
    members = [
        ("Abdulelah Adel Alhinity", "(223023047)"),
        ("Bashar Ibrahem Farhat",   "(223039656)"),
        ("Meshal Mohamed Alzwadi",  "(223048650)"),
    ]
    mtbl = doc.add_table(rows=len(members), cols=2)
    mtbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    mtbl.autofit = False
    set_borderless(mtbl)
    for idx, (nm, sid) in enumerate(members):
        c0, c1 = mtbl.rows[idx].cells
        c0.width, c1.width = Inches(2.25), Inches(1.15)
        set_cell_margins(c0, top=25, bottom=25, left=40, right=40)
        set_cell_margins(c1, top=25, bottom=25, left=40, right=40)
        p0, p1 = c0.paragraphs[0], c1.paragraphs[0]
        p0.alignment, p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT
        p0.paragraph_format.space_after = p1.paragraph_format.space_after = Pt(0)
        r0, r1 = p0.add_run(nm), p1.add_run(sid)
        r0.font.name = r1.font.name = "Times New Roman"
        r0.font.size = r1.font.size = Pt(11.0)
        r0.font.color.rgb = r1.font.color.rgb = C_BLACK

    center_line("Supervised by", 11.0, bold=True, before=22, after=6)
    center_line("Dr. Mohammed Faisal Siddiqe", 11.0, after=22)

    center_line(
        "Target Platform: ESA 86/88-3 (Intel 8086)  |  ESP32 DevKit  |  Python 3 & Web Dashboard",
        9.5, color=C_INK, after=6,
    )
    prepo = doc.add_paragraph()
    prepo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    prepo.paragraph_format.space_before = Pt(0)
    prepo.paragraph_format.space_after = Pt(16)
    rr1 = prepo.add_run("Source Repository: ")
    rr1.font.name = "Times New Roman"; rr1.font.size = Pt(9.5); rr1.font.bold = True; rr1.font.color.rgb = C_INK
    add_hyperlink(prepo, GITHUB_URL, GITHUB_URL, size=9.5)
    center_line("December 2026", 11.0, after=0)

    # ---------------- SECTION 2: FRONT MATTER (Roman numeral i)
    s2 = doc.add_section(WD_SECTION.NEW_PAGE)
    s2.page_width, s2.page_height = Inches(8.5), Inches(11.0)
    s2.top_margin, s2.bottom_margin = Inches(0.85), Inches(0.80)
    s2.left_margin, s2.right_margin = Inches(1.0), Inches(1.0)
    set_page_number_format(s2, fmt="lowerRoman", start=1)
    configure_running_hf(s2, page_width_in=6.5)

    p_abs = doc.add_paragraph()
    p_abs.paragraph_format.space_before = Pt(0)
    p_abs.paragraph_format.space_after = Pt(3)
    ra = p_abs.add_run("Abstract")
    ra.font.name = "Times New Roman"; ra.font.size = Pt(12.5); ra.font.bold = True; ra.font.color.rgb = C_BLACK

    for abs_txt in (
        "This report presents the architecture, hardware interfacing, firmware design, and verification "
        "of an interactive ten-level Simon Says memory game built around the Intel 8086 microprocessor "
        "on the ESA 86/88-3 laboratory trainer. Throughout operation, the 8086 remains the sole "
        "authoritative game controller: it generates pseudo-random color sequences with a 16-bit "
        "Galois Linear Feedback Shift Register (LFSR), stores the sequence in RAM at `0000:2500h`, "
        "validates every player response, maintains game level and remaining lives, and updates the "
        "onboard 20×4 character LCD via its 8255 Programmable Peripheral Interface (PPI).",
        "Because the ESA 86/88-3 uses 5 V TTL and ±12 V RS-232 signaling while the ESP32 operates "
        "strictly at 3.3 V CMOS logic, direct wiring between the two boards risks permanent GPIO "
        "damage. The design eliminates this hazard through an electrically isolated Dual-USB Windows "
        "laptop bridge (deployed at the lab bench with zero extra hardware) and also supports an "
        "optional Direct Mode via a 3.3 V MAX3232 transceiver on ESP32 UART2. The complete five-file "
        "firmware and software suite (1,236 lines total) passed all 26 automated verification tests "
        "and was physically deployed and validated live on the laboratory ESA 86/88-3 trainer "
        "(`COM3`) and 38-pin ESP32 breadboard (`COM4`).",
    ):
        pa = doc.add_paragraph()
        pa.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pa.paragraph_format.first_line_indent = Inches(0.22)
        pa.paragraph_format.space_before = Pt(0)
        pa.paragraph_format.space_after = Pt(3.0)
        pa.paragraph_format.line_spacing = 1.10
        add_rich_runs(pa, abs_txt, size=9.8)

    pk = doc.add_paragraph()
    pk.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pk.paragraph_format.space_after = Pt(6)
    rk1 = pk.add_run("Keywords: ")
    rk1.font.name = "Times New Roman"; rk1.font.size = Pt(9.5); rk1.font.bold = True
    rk2 = pk.add_run("Intel 8086; ESA 86/88-3; Assembly Language; ESP32; Serial Communication; Voltage Isolation; Embedded Systems.")
    rk2.font.name = "Times New Roman"; rk2.font.size = Pt(9.5)

    # Live Word TOC
    p_toc_h = doc.add_paragraph()
    p_toc_h.paragraph_format.space_before = Pt(2)
    p_toc_h.paragraph_format.space_after = Pt(2)
    rtoc = p_toc_h.add_run("Contents")
    rtoc.font.name = "Times New Roman"; rtoc.font.size = Pt(12.5); rtoc.font.bold = True

    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.space_after = Pt(5)
    add_field(p_toc, 'TOC \\o "1-2" \\h \\z \\u', "Times New Roman", 9.5)

    # List of Acronyms (2-column clean borderless table, exact reference style)
    p_acr = doc.add_paragraph()
    p_acr.paragraph_format.space_before = Pt(3)
    p_acr.paragraph_format.space_after = Pt(2)
    p_acr.paragraph_format.keep_with_next = True
    racr = p_acr.add_run("List of Acronyms")
    racr.font.name = "Times New Roman"; racr.font.size = Pt(12.5); racr.font.bold = True

    acronyms = [
        ("CPU",   "Central Processing Unit",           "LCD",  "Liquid Crystal Display"),
        ("DUART", "Dual Universal Async. Rx/Tx",       "LED",  "Light-Emitting Diode"),
        ("ESA",   "Electro Systems Associates",        "LFSR", "Linear Feedback Shift Register"),
        ("FSM",   "Finite State Machine",              "PPI",  "Programmable Peripheral Interface"),
        ("GPIO",  "General-Purpose Input/Output",      "PWM",  "Pulse-Width Modulation"),
        ("HEX",   "Intel Hexadecimal Object Format",   "TTL",  "Transistor-Transistor Logic"),
        ("HTTP",  "Hypertext Transfer Protocol",       "UART", "Universal Async. Receiver/Transmitter"),
    ]
    atbl = doc.add_table(rows=len(acronyms), cols=4)
    atbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    atbl.autofit = False
    set_borderless(atbl)
    aw = [0.68, 2.57, 0.65, 2.60]
    for i, (a1, d1, a2, d2) in enumerate(acronyms):
        vals = (a1, d1, a2, d2)
        for j, v in enumerate(vals):
            cell = atbl.rows[i].cells[j]
            cell.width = Inches(aw[j])
            set_cell_margins(cell, top=14, bottom=14, left=20, right=30)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(v)
            r.font.name = "Times New Roman"; r.font.size = Pt(9.0)
            r.font.bold = (j in (0, 2))
            r.font.color.rgb = C_BLACK

    # ---------------- SECTION 3: MAIN REPORT (Arabic numerals starting at 1)
    s3 = doc.add_section(WD_SECTION.NEW_PAGE)
    s3.page_width, s3.page_height = Inches(8.5), Inches(11.0)
    s3.top_margin, s3.bottom_margin = Inches(0.88), Inches(0.80)
    s3.left_margin, s3.right_margin = Inches(1.0), Inches(1.0)
    set_page_number_format(s3, fmt="decimal", start=1)
    configure_running_hf(s3, page_width_in=6.5)

    # ---- SECTION 1
    add_h1(doc, "1  Introduction")
    add_h2(doc, "1.1  Background and Problem Statement")
    add_para(
        doc,
        "Computer peripheral interfacing laboratories typically demonstrate 8086 assembly through short, "
        "isolated register exercises. Building an interactive Simon Says memory game connects 16-bit "
        "8086 instructions, RAM arrays, polled serial I/O, and parallel LCD control into a cohesive "
        "real-time system. The principal engineering challenge is keeping the Intel 8086 on the ESA "
        "86/88-3 trainer as the authoritative game processor while interfacing modern 3.3 V ESP32 "
        "peripherals (LEDs, pushbuttons, buzzer) without exposing the ESP32 to incompatible 5 V TTL "
        "or ±12 V RS-232 voltage levels.",
    )

    add_h2(doc, "1.2  Project Objectives and System Specifications")
    add_bullets(
        doc,
        [
            ("Authoritative 8086 Logic: ", "Generate sequences via LFSR, validate inputs, track 10 levels and 3 lives, and update the trainer's 20×4 LCD strictly inside 16-bit 8086 assembly."),
            ("Safe Voltage-Domain Isolation: ", "Prevent 5 V/±12 V damage to the 3.3 V ESP32 via a Dual-USB Windows Laptop Bridge (Option 1 bench handoff, $0 extra parts), with an optional Direct Mode using a 3.3 V MAX3232 transceiver."),
            ("Deterministic Synchronization: ", "Use an explicit `'P' → 'Y'` serial handshake, calibrated LCD strobe timing (`LCD_DELAY = 0600h`), and pre-LCD status transmission so hardware buttons and the round timer remain synchronized."),
            ("Modular Software Architecture: ", "Organize the 8086 firmware, non-blocking ESP32 co-processor, unified Python serial bridge, and offline web dashboard cleanly (1,236 lines total) with protocol-level simulation for pre-lab testing."),
        ],
    )

    add_booktabs_table(
        doc,
        ["Specification", "System Implementation"],
        [
            ("Master Processor",       "Intel 8086 on ESA 86/88-3 trainer (`ORG 2500h`, 624 B `.bin` / 40-record `.hex`)"),
            ("I/O Co-Processor",       "38-pin ESP32 DevKit (3.3 V CMOS; CP2102 USB; 4 LEDs, 4 buttons, piezo buzzer)"),
            ("Host Bridge & Web UI",   "Windows 11 Python 3.11 (`bridge.py`, 473 lines) + offline UI (`index.html`, 176 lines)"),
            ("Serial Framing",         "ESA DUART Ch. A: 9600 baud, 8N2 (`COM3`); ESP32 USB: 115200 baud, 8N1 (`COM4`)"),
            ("Game Rules & Scoring",   "10 levels, 3 lives, response timer `max(10, 2L + 5)` s, 100 pts/level (1,000 max)"),
            ("System Verification",    "26/26 automated tests + live physical bench validation (`[CHECK] 8086=OK ESP32=OK`)"),
        ],
        [1.95, 4.55],
        caption="Table 1: Hardware, software, and protocol specifications for the Simon Says system.",
    )

    add_figure(
        doc,
        ASSETS / "v2_extracted" / "image1.jpeg",
        width_in=4.65,
        caption="Figure 1: Laboratory ESA 86/88-3 trainer executing ESA 86 Monitor V6.0 (9600 baud, 8086 mode) with onboard 20×4 LCD.",
    )

    # ---- SECTION 2
    add_h1(doc, "2  System Architecture and Voltage-Level Isolation")
    add_h2(doc, "2.1  Functional Allocation")
    add_para(
        doc,
        "Figure 2 illustrates the four-tier architecture. Rather than offloading game logic to the "
        "ESP32 or host PC, all state transitions originate in the Intel 8086. The ESP32 acts purely "
        "as a deterministic I/O peripheral (flashing LEDs, debouncing switches, and synthesizing soft "
        "audio cues), while `bridge.py` routes frames, tracks the round response deadline, and serves "
        "the local browser interface.",
    )

    add_figure(
        doc,
        ASSETS / "fig1_v3_architecture.png",
        width_in=6.45,
        caption="Figure 2: Dual-USB isolated architecture (Option 1 Windows laptop bridge) and optional 3.3 V MAX3232 direct link.",
    )

    add_booktabs_table(
        doc,
        ["Subsystem", "Voltage Domain", "Primary Responsibilities"],
        [
            ("ESA 86/88-3 (8086)", "5 V TTL / ±12 V RS-232", "LFSR sequence generation, 10-byte RAM storage, answer validation, level/lives logic, 20×4 LCD driver."),
            ("ESP32 DevKit",       "3.3 V CMOS (USB 5 V)",   "4 RGBY LEDs, 4 debounced buttons (30 ms), soft-envelope PWM buzzer, optional UART2 hex relay."),
            ("Python Bridge",      "Windows Laptop (USB)",   "Routes 8086 ↔ ESP32 frames, enforces round deadline, schedules FX cues, serves local HTTP API."),
            ("Web Dashboard",      "Local Browser (:8000)",  "Displays level, score, 3 hearts, countdown bar, active pads, link check, and live serial monitor."),
        ],
        [1.45, 1.50, 3.55],
        caption="Table 2: Functional allocation and electrical domains across system subsystems.",
    )

    add_h2(doc, "2.2  Resolving the 5 V / RS-232 vs. 3.3 V Interfacing Hazard")
    add_para(
        doc,
        "The ESA 86/88-3 8255 PPI headers output 5.0 V TTL logic, and its DB9 serial interface swings "
        "between ±10 V and ±12 V RS-232 levels. By contrast, ESP32 GPIOs are strictly 3.3 V CMOS "
        "(absolute maximum VDD + 0.3 V ≈ 3.6 V) and are not 5 V-tolerant. Wiring the two boards "
        "directly forward-biases the ESP32's internal ESD clamp diodes and risks permanent silicon "
        "failure.",
    )
    add_para(
        doc,
        "The primary recommended solution is the Dual-USB PC Bridge deployed via Option 1 (Lab Desktop "
        "Load + Personal Windows Laptop Handoff). Because university laboratory desktops are typically "
        "locked down (restricting Python, USB serial drivers, or third-party tools), the ESA 86/88-3 "
        "program is loaded once from the lab desktop and then bridged on the team's own Windows laptop "
        "using two isolated USB links (Figure 3):",
    )
    add_bullets(
        doc,
        [
            ("Load Once on the Lab Desktop: ", "Download `simon.hex` onto the ESA 86/88-3 at `9600 8N2` and start execution (`G 0000:2500`) until the onboard LCD displays `PRESS START`."),
            ("Hot-Transfer USB Cable Without Resetting: ", "Leaving the ESA trainer powered on (so the 8086 program remains resident in RAM), unplug the ESA USB-to-RS232 cable from the lab desktop and plug it into the personal Windows laptop alongside the ESP32 breadboard's USB cable."),
            ("Run the Dual-USB Bridge on Windows: ", "Launch `python bridge.py --esa COMx --esp COMy` (detailed in Section 6.1). This provides $0 extra hardware cost, zero code changes, 100% electrical isolation between the 5 V/±12 V trainer and 3.3 V ESP32, and full live web dashboard support."),
        ],
        numbered=True,
    )
    add_para(
        doc,
        "For optional single-cable operation without a dual-USB host link, the firmware and bridge "
        "also support Direct Mode (`--direct`), where a 3.3 V-powered MAX3232 transceiver (never a "
        "5 V MAX232) translates the ESA DB9 signals safely for ESP32 UART2 (`RX=GPIO16`, `TX=GPIO17`).",
        indent=False,
    )

    add_figure(
        doc,
        ASSETS / "esa_rs232_power.jpg",
        width_in=4.25,
        caption="Figure 3: ESA regulated DC power supply and USB-to-RS232 serial interface board used in the laboratory setup.",
    )

    # ---- SECTION 3
    add_h1(doc, "3  Hardware and Breadboard Circuit Design")
    add_h2(doc, "3.1  Components and ESP32 GPIO Pin Assignment")
    add_para(
        doc,
        "The ESP32 peripheral breadboard uses nine active GPIOs spanning both internal register banks "
        "(Port 0: `GPIO 0–31`; Port 1: `GPIO 32–39`) while avoiding boot-strapping pins (`0, 2, 12, 15`) "
        "and leaving UART2 (`GPIO 16/17`) free. Table 3 summarizes the pin mapping and electrical "
        "interface, and Figure 4 depicts the complete breadboard circuit.",
    )

    add_booktabs_table(
        doc,
        ["Function", "ESP32 GPIO", "GPIO Bank", "Electrical Interface"],
        [
            ("Red LED (Color 0)",    "`GPIO 25`", "Port 0 (0–31)",  "OUTPUT → 220–330 Ω → LED anode; cathode to GND"),
            ("Green LED (Color 1)",  "`GPIO 26`", "Port 0 (0–31)",  "OUTPUT → 220–330 Ω → LED anode; cathode to GND"),
            ("Blue LED (Color 2)",   "`GPIO 27`", "Port 0 (0–31)",  "OUTPUT → 220–330 Ω → LED anode; cathode to GND"),
            ("Yellow LED (Color 3)", "`GPIO 14`", "Port 0 (0–31)",  "OUTPUT → 220–330 Ω → LED anode; cathode to GND"),
            ("Button 0 (Red)",       "`GPIO 32`", "Port 1 (32–39)", "INPUT_PULLUP; normally open switch to GND (30 ms debounce)"),
            ("Button 1 (Green)",     "`GPIO 33`", "Port 1 (32–39)", "INPUT_PULLUP; normally open switch to GND (30 ms debounce)"),
            ("Button 2 (Blue)",      "`GPIO 18`", "Port 0 (0–31)",  "INPUT_PULLUP; normally open switch to GND (30 ms debounce)"),
            ("Button 3 (Yellow)",    "`GPIO 19`", "Port 0 (0–31)",  "INPUT_PULLUP; normally open switch to GND (30 ms debounce)"),
            ("Buzzer Output",        "`GPIO 23`", "Port 0 (0–31)",  "LEDC PWM (passive) or digital (active); 220 Ω series resistor"),
            ("Optional ESA UART2",   "`GPIO 16/17`", "Port 0 (0–31)", "3.3 V MAX3232 RX/TX for `--direct` mode only"),
        ],
        [1.50, 0.95, 1.15, 2.90],
        caption="Table 3: ESP32 breadboard GPIO pin assignments and electrical configurations.",
    )

    add_figure(
        doc,
        ASSETS / "fig2_esp32_wiring_safety.png",
        width_in=6.45,
        caption="Figure 4: ESP32 breadboard wiring diagram (9 active GPIOs + optional MAX3232 UART2) and electrical isolation note.",
    )

    add_h2(doc, "3.2  Breadboard Assembly and Electrical Protection Notes")
    add_para(
        doc,
        "At 3.3 V logic with a 220 Ω resistor and a red LED (Vf ≈ 2.0 V), LED current is "
        "I_LED = (3.3 − 2.0) / 220 ≈ 5.9 mA (3.9 mA with 330 Ω), well within the ESP32's 12 mA "
        "recommended per-pin limit. Unlike input-only pins `GPIO 34–39`, `GPIO 32` and `GPIO 33` "
        "support internal pull-up resistors, eliminating external pull-up wiring. During physical "
        "construction on a full-size solderless breadboard (Figure 5), the 38-pin ESP32-DevKitC was "
        "mounted across rows 1–19 with both blue `−` ground rails tied directly to ESP32 `GND` pins "
        "(and bridged across split rail sections), ensuring a reliable return path for all four LED "
        "cathodes, four pushbuttons, and the piezo buzzer. Boot-strapping pins (`GPIO 0`, `GPIO 2`, "
        "and `GPIO 12`) were kept free of external circuitry to preserve reliable flash voltage "
        "selection and UART firmware uploading. For higher-current or magnetic buzzers, an NPN "
        "transistor driver and flyback diode should be used; for active fixed-pitch buzzers, set "
        "`ACTIVE_BUZZER = 1` in `simon_esp32.ino`.",
    )

    add_figure(
        doc,
        ASSETS / "lab_breadboard_top.jpg",
        width_in=5.10,
        caption="Figure 5: Assembled 38-pin ESP32 peripheral breadboard showing the four RGBY LEDs with 220 Ω resistors, four grounded pushbuttons, passive piezo buzzer, and common ground rails.",
    )

    # ---- SECTION 4
    add_h1(doc, "4  Game Algorithm, Timing, and Serial Protocol")
    add_h2(doc, "4.1  Finite State Machine and Progressive Difficulty")
    add_para(
        doc,
        "Each game progresses through ten levels starting with three lives. Upon receiving `'S'`, "
        "the 8086 seeds its 16-bit Galois LFSR (`0B400h`, stepped eight times per color to avoid "
        "adjacent bit correlation), stores color `seq[0]`, and transmits `RA3<seq>\\r\\n`. Each cleared "
        "level awards 100 points (1,000 maximum) and appends one color; wrong inputs or timeouts "
        "deduct one life and replay the exact same sequence. Response time scales as "
        "`max(10, 2 × level + 5)` seconds while LED flash duration tightens from 520 ms to 250 ms "
        "(Figure 6 and Table 4).",
    )

    add_figure(
        doc,
        ASSETS / "fig4_game_state_machine.png",
        width_in=6.45,
        caption="Figure 6: (a) Authoritative 8086 five-state game machine and (b) progressive response deadline and LED pacing curve.",
    )

    add_booktabs_table(
        doc,
        ["Level", "Code", "Sequence Length", "LED ON / Gap", "Response Deadline", "Score on Clear"],
        [
            ("Level 1",  "`A`", "1 color",   "520 / 220 ms", "10 s", "100 pts"),
            ("Level 3",  "`C`", "3 colors",  "460 / 196 ms", "11 s", "300 pts"),
            ("Level 5",  "`E`", "5 colors",  "400 / 172 ms", "15 s", "500 pts"),
            ("Level 8",  "`H`", "8 colors",  "310 / 136 ms", "21 s", "800 pts"),
            ("Level 10", "`J`", "10 colors", "250 / 110 ms", "25 s", "1,000 pts (Win)"),
        ],
        [0.85, 0.65, 1.15, 1.20, 1.35, 1.30],
        caption="Table 4: Representative timing, LED flash pacing, and scoring across Levels 1–10.",
    )

    add_h2(doc, "4.2  Serial Protocol and 'P' → 'Y' Synchronization Handshake")
    add_para(
        doc,
        "To guarantee deterministic turn synchronization without arbitrary host wait loops, the 8086 "
        "firmware uses a calibrated LCD strobe delay (`LCD_DELAY = 0600h`, ~3.3 ms/character), "
        "transmits `R`/`G`/`W` frames before refreshing the onboard 20×4 LCD, and sends an explicit "
        "`'Y'` acknowledgement immediately after `'P'` finishes updating the LCD to `YOUR TURN` "
        "(Figure 7). The bridge arms the ESP32 pushbuttons (`ARM 1`) and starts the response "
        "countdown strictly upon receiving `'Y'` (backed by a 0.8 s safety guard timer).",
    )

    add_figure(
        doc,
        ASSETS / "fig3_protocol_sequence.png",
        width_in=6.45,
        caption="Figure 7: End-to-end serial and HTTP message sequence highlighting the 'P' → 'Y' synchronization handshake.",
    )

    add_booktabs_table(
        doc,
        ["Serial Link", "Direction", "Message Format", "Meaning / Function"],
        [
            ("ESA 9600 8N2",   "PC → 8086",  "`S | P | T | H | 0..3`",      "Start; Player turn; Timeout; Hello check; Button press (0=R,1=G,2=B,3=Y)."),
            ("ESA 9600 8N2",   "8086 → PC",  "`R<A-J><0-3><seq>\\r\\n`",    "New or replayed round with level code, remaining lives, and color digits."),
            ("ESA 9600 8N2",   "8086 → PC",  "`Y|K|W|G|H <A-J><0-3>\\r\\n`","Y: LCD ready; K: partial match; W: win; G: game over; H: hello reply."),
            ("ESP 115200 8N1", "PC → ESP32", "`SHOW <on> <gap> <seq>`",     "Play LED + buzzer sequence non-blockingly; emits `LED` events then `DONE`."),
            ("ESP 115200 8N1", "PC → ESP32", "`ARM 0|1 | FX <k> | OFF | PING`", "Gate buttons; trigger START/OK/BAD/WIN/LOSE cues; stop outputs; ping."),
            ("ESP 115200 8N1", "ESP32 → PC", "`READY | PONG | BTN | LED | DONE`", "Boot banner; ping reply; debounced press; LED mirror; playback complete."),
            ("Direct Mode",    "PC ↔ ESP32", "`TX <hex> / RX <hex>`",       "Tunnels raw 8086 DUART bytes over ESP32 UART2 (`GPIO 16/17`)."),
        ],
        [1.15, 0.85, 1.80, 2.70],
        caption="Table 5: Complete serial communication protocol specification.",
    )

    # ---- SECTION 5
    add_h1(doc, "5  Software Implementation and Compact Architecture")
    add_h2(doc, "5.1  ESA 86/88-3 I/O Map and 8086 Assembly (simon.asm)")
    add_para(
        doc,
        "The 8086 firmware (`firmware_8086/simon.asm`, 315 lines; Appendix A) targets strict 16-bit "
        "real mode (`bits 16`, `cpu 8086`, `org 2500h`) and assembles via NASM into a 624-byte binary "
        "(`simon.bin`). Utility `bin2hex.py` (51 lines) packages the binary into 40 checksum-verified "
        "Intel HEX records (`simon.hex`) anchored at `0000:2500h`. Table 6 lists the trainer I/O ports.",
    )

    add_booktabs_table(
        doc,
        ["Port (Hex)", "Peripheral IC", "Role in simon.asm"],
        [
            ("`0FFA2h`", "SCN2681 DUART Ch. A Status", "Bit 0 (`01h`) = RxRDY; Bit 2 (`04h`) = TxRDY."),
            ("`0FFA6h`", "SCN2681 DUART Ch. A Data",   "8-bit bidirectional serial receive/transmit register (9600 8N2)."),
            ("`0FFDEh`", "Intel 8255 PPI Control",     "Configured with `80h` (Mode 0, Ports A, B, C as outputs)."),
            ("`0FFD8h`", "8255 Port A (LCD Data)",     "8-bit parallel command/character bus to onboard 20×4 HD44780 LCD."),
            ("`0FFDCh`", "8255 Port C (LCD Control)",  "Command strobe `06h → 08h → 00h`; data strobe `F4h → F2h → FAh → F2h`."),
        ],
        [1.00, 1.95, 3.55],
        caption="Table 6: ESA 86/88-3 I/O port map used by simon.asm.",
    )

    add_h2(doc, "5.2  ESP32 Firmware, Unified Python Bridge, and Web Dashboard")
    add_para(
        doc,
        "The companion co-processor firmware, host bridge, and browser dashboard are organized into "
        "three modular files using unified protocol-level abstractions:",
    )
    add_bullets(
        doc,
        [
            ("Non-Blocking ESP32 Firmware (`simon_esp32.ino`, 221 lines, Appendix B): ", "Four cooperative `millis()` services drive LEDs, 30 ms switch debouncing, soft attack/release PWM audio (`440, 523, 659, 784 Hz`), and UART2 tunneling. Preprocessor guards support both Arduino-ESP32 Core 2.x and 3.x LEDC APIs, custom `ToneNote`/`LedFrame` types are declared ahead of Arduino auto-prototyping, and `FXN_*`/`FXF_*` naming avoids ESP32 Newlib's POSIX `F_OK` macro. Compiled cleanly on Arduino IDE 2.3.11 (`322,271 B` flash / 24%, `23,596 B` dynamic RAM / 7%)."),
            ("Unified Python Bridge (`bridge.py`, 473 lines, Appendix C): ", "A single `LineSerial` class serves both ESA (8N2) and ESP32 (8N1). Most importantly, Demo Mode is implemented via tiny protocol-level `DemoEsa` and `DemoEsp` transport stubs that speak the identical `R`/`Y`/`K`/`W`/`G` and `SHOW`/`DONE`/`BTN` frames, eliminating duplicated game logic and exercising the real bridge state machine."),
            ("Offline Web Dashboard (`index.html`, 176 lines, Appendix D): ", "Self-contained HTML/CSS/JS with zero external CDN dependencies. Polls `GET /state` every 80 ms, renders connection status, HUD metrics, four GPIO-labeled pads, and a live serial monitor, and rejects browser pad clicks (`HTTP 409`) whenever running in hardware mode."),
        ],
    )

    # ---- SECTION 6
    add_h1(doc, "6  Implementation Procedure, Verification, and Conclusion")
    add_h2(doc, "6.1  Laboratory Implementation Methodology (Windows Option 1)")
    add_para(
        doc,
        "The complete system was implemented and commissioned in the computer peripherals laboratory "
        "using a structured six-stage bring-up methodology on a Windows 11 host (`Python 3.11.5`, "
        "`pyserial 3.5`, and `Arduino IDE 2.3.11`), isolating the 5 V/±12 V ESA 86/88-3 trainer from "
        f"the 3.3 V ESP32 breadboard (Figure 8). All source files, firmware binaries, and test suites "
        f"are publicly archived at {GITHUB_URL}:",
    )
    add_bullets(
        doc,
        [
            ("Host Serial Driver Provisioning: ", "Installed `pyserial` (`python -m pip install pyserial`) and deployed the official Microsoft WHQL-signed Silicon Labs CP210x Universal Windows Driver (`v11.5.0.417`, `silabser.inf`) via `pnputil /add-driver ... /install` for the ESP32 bridge chip (`USB\\VID_10C4&PID_EA60` → `COM4`), alongside the FTDI USB–RS232 driver (`COM3`) for the ESA 86/88-3 serial interface."),
            ("ESP32 Firmware Build & Flashing: ", "Verified the 38-pin ESP32 breadboard layout (rows 1–19, grounded left/right `−` rails, LED cathodes grounded, boot-strapping pins `GPIO 0/2/12` free). Entered UART download mode (using a temporary `IO0 → GND` jumper or `BOOT` + `EN` sequence), flashed `simon_esp32.ino` over `COM4` (`322,271 B` flash, `23,596 B` RAM), removed the download jumper, pressed `EN`, and kept Arduino Serial Monitor closed."),
            ("ESP32 Peripheral Sub-Unit Testing: ", "Verified live serial communication on `COM4` (`115200 8N1`): confirmed `PING → PONG 3.0`, executed `SHOW 500 200 0123` to verify sequential Red–Green–Blue–Yellow LED illumination and four rising piezo tones (`DONE`), and issued `ARM 1` to verify clean single-event debounced reporting across all four pushbuttons (`BTN 0..3`)."),
            ("8086 Binary Loading & Option 1 Handoff: ", "Downloaded `simon.hex` (`624 B`, 40 checksum-verified records at `0000:2500h`) to the ESA 86/88-3 at `9600 8N2` and transferred the ESA USB–RS232 cable to the Windows laptop (`COM3`) without cutting trainer power. Verified intact RAM contents via ESA Monitor (`D 0000:2500,250F` → `0E 1F FC C6 06 0B 27 00 C7 06 0C 27 E1 AC BA DE`)."),
            ("Live 8086 Execution & Handshake Check: ", "Started execution at `0000:2500` (`G 0000:2500`) over `COM3` and verified real 8086 replies: `H → HA3`, `S → RA32`, and `P → YA3` (confirming LCD refresh and deterministic turn-ready acknowledgement on physical hardware)."),
            ("Dual-USB Bridge & Web Dashboard Launch: ", "Executed the live dual-serial link check (`[CHECK] 8086=OK ESP32=OK`), started the local HTTP server (`http://127.0.0.1:8000`), verified green `8086: Online` and `ESP32: v3.0` status indicators in the browser, and operated gameplay using the physical breadboard buttons."),
        ],
        numbered=True,
    )
    add_cmd_block(
        doc,
        [
            "python -m pip install pyserial                   # Install Windows serial library (once)",
            "python bridge.py --list-ports                    # Confirm ESA (COM3) & ESP32 (COM4)",
            "python bridge.py --esa COM3 --esp COM4 --check   # Output: [CHECK] 8086=OK ESP32=OK",
            "python bridge.py --esa COM3 --esp COM4           # Start Dual-USB Bridge -> :8000",
            "python bridge.py --demo                          # Optional offline simulator mode",
        ],
    )

    add_figure(
        doc,
        ASSETS / "lab_bench_live.jpg",
        width_in=4.55,
        caption="Figure 8: Integrated laboratory bench setup showing the powered 38-pin ESP32 breadboard connected to the Windows laptop alongside the ESA USB–RS232 interface and regulated DC power supply.",
    )

    add_h2(doc, "6.2  Automated and Physical Laboratory Verification Results")
    add_para(
        doc,
        "Verification proceeded in two stages: exhaustive pre-lab automated testing against the exact "
        "production binaries (Table 7, 26/26 passed), followed by live physical bench integration on "
        "the laboratory ESA 86/88-3 trainer and ESP32 breadboard (Table 8, all bench checks passed).",
    )

    add_booktabs_table(
        doc,
        ["Test Suite", "Target Verified", "Coverage Summary", "Result"],
        [
            ("8086 CPU Emulation",  "NASM `simon.bin` (624 B) on Unicorn 8086", "Boot LCD, `'H'` hello, `'P'→'Y'` handshake, 10-level growth, wrong retry, `'T'` timeout, `WJ3` victory, LFSR 4-color spread.", "9/9 PASS"),
            ("ESP32 Firmware",      "`simon_esp32.ino` (Core 3 & Core 2)",      "Boot/PING, bad SHOW guard, LED/buzzer SHOW+DONE, 30 ms debounce + ARM gating, FX cues + OFF, UART2 TX/RX tunnel.", "12/12 PASS"),
            ("Full-Stack E2E",      "`simon.bin` + ESP32 + `bridge.py` + HTTP", "Full 10-level victory (55 presses, 1,000 pts), wrong+timeout+Game Over, Direct MAX3232 mode + 409 lock, and Demo simulator.", "5/5 PASS"),
        ],
        [1.30, 1.65, 2.75, 0.80],
        caption="Table 7: Automated verification results across CPU emulation, firmware, and full-stack integration (26/26 passed).",
    )

    add_booktabs_table(
        doc,
        ["#", "Physical Lab Test", "Observed Laboratory Hardware Outcome", "Status"],
        [
            ("1", "ESP32 Driver & Flash",   "CP2102 (`v11.5.0.417`) active on `COM4`; Arduino IDE 2.3.11 compiled (`322,271 B` / 24% flash) and flashed cleanly; replied `PONG 3.0`.", "PASS"),
            ("2", "LEDs, Buzzer & Buttons", "`SHOW 500 200 0123` swept all 4 RGBY LEDs + 4 tones (`DONE`); `ARM 1` confirmed 4/4 single-event debounced presses (`BTN 0..3`).", "PASS"),
            ("3", "8086 RAM & Live Protocol","`D 0000:2500,250F` matched `simon.bin` byte-for-byte; `G 0000:2500` ran on ESA `COM3` (`9600 8N2`) and returned `HA3`, `RA32`, and `YA3`.", "PASS"),
            ("4", "Dual-USB Bridge Check",  "`python bridge.py --esa COM3 --esp COM4 --check` verified `[CHECK] 8086=OK ESP32=OK` with zero electrical contact between 5 V and 3.3 V.", "PASS"),
            ("5", "Integrated Live Play",   "Local web server (`http://127.0.0.1:8000`) connected both green status badges and coordinated live 8086 LCD + ESP32 breadboard rounds.", "PASS"),
        ],
        [0.30, 1.48, 4.10, 0.62],
        caption="Table 8: Physical laboratory bench verification outcomes recorded on the ESA 86/88-3 and ESP32 setup.",
    )

    add_h2(doc, "6.3  Conclusion and References")
    add_para(
        doc,
        "This project successfully designed, implemented, and physically validated an interactive "
        "10-level Simon Says embedded system centered on the legacy 16-bit Intel 8086 microprocessor. "
        "By keeping all game logic, LFSR sequence generation, input validation, and 20×4 LCD output "
        "inside compact 8086 assembly while isolating the 3.3 V ESP32 peripherals through the "
        "Option 1 Dual-USB Windows bridge and the deterministic `'P' → 'Y'` serial handshake, the "
        "system achieved 26/26 automated test passes and full live operation on the laboratory bench "
        "(`COM3` ESA 86/88-3 and `COM4` ESP32).",
    )
    add_bullets(
        doc,
        [
            ("[1] ", "Electro Systems Associates, ESA 86/88-3 Microcomputer System User's Manual (DUART Ch. A & 8255 LCD Interface)."),
            ("[2] ", "Intel Corporation, iAPX 86/88, 186/188 User's Manual — Programmer's Reference."),
            ("[3] ", "Espressif Systems, ESP32 Technical Reference Manual & Datasheet (3.3 V GPIO Ratings, LEDC PWM, UART2)."),
            ("[4] ", "Texas Instruments, MAX3232 3-V to 5.5-V Multichannel RS-232 Line Driver/Receiver Datasheet."),
            ("[5] ", f"Project GitHub Repository (8086 Assembly, ESP32 Firmware, Python Bridge, Demo Video, and Test Suite): {GITHUB_URL}."),
        ],
        plain=True,
    )

    # ---------------- APPENDICES (Clean Booktabs Code Listings)
    add_h1(doc, "Appendix A: Intel 8086 Assembly Source Code (simon.asm)", page_break=True)
    add_para(
        doc,
        "Listing 1 provides the complete 16-bit NASM assembly source (`315` lines, `624` bytes flat "
        "binary at `0000:2500h`). Listing 2 gives the companion Intel HEX converter (`bin2hex.py`).",
        indent=False,
    )
    add_code_listing(doc, "Listing 1: Intel 8086 game controller (firmware_8086/simon.asm).", ROOT / "firmware_8086" / "simon.asm")
    add_code_listing(doc, "Listing 2: Flat binary to Intel HEX utility (firmware_8086/bin2hex.py).", ROOT / "firmware_8086" / "bin2hex.py")

    add_h1(doc, "Appendix B: ESP32 I/O Firmware Source Code (simon_esp32.ino)", page_break=True)
    add_para(
        doc,
        "Listing 3 presents the non-blocking ESP32 co-processor sketch (`221` lines), compatible with "
        "Arduino-ESP32 Core 2.x and 3.x and supporting both Dual-USB and Direct MAX3232 modes.",
        indent=False,
    )
    add_code_listing(doc, "Listing 3: ESP32 peripheral controller (firmware_esp32/simon_esp32/simon_esp32.ino).", ROOT / "firmware_esp32" / "simon_esp32" / "simon_esp32.ino")

    add_h1(doc, "Appendix C: Python Communication Bridge (bridge.py)", page_break=True)
    add_para(
        doc,
        "Listing 4 shows the Python 3.9+ communication bridge (`473` lines), featuring "
        "unified `LineSerial` I/O, optional Direct MAX3232 tunneling, protocol-level demo stubs, and "
        "the local threaded HTTP server.",
        indent=False,
    )
    add_code_listing(doc, "Listing 4: Python serial bridge and HTTP server (bridge/bridge.py).", ROOT / "bridge" / "bridge.py")

    add_h1(doc, "Appendix D: Offline Web Dashboard (index.html)", page_break=True)
    add_para(
        doc,
        "Listing 5 provides the self-contained, zero-CDN web interface (`176` lines) served at "
        "`http://127.0.0.1:8000`.",
        indent=False,
    )
    add_code_listing(doc, "Listing 5: Offline web dashboard (bridge/index.html).", ROOT / "bridge" / "index.html")

    OUT_DOCX_LOCAL.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX_LOCAL))
    print(f"Built draft Word report: {OUT_DOCX_LOCAL}")


if __name__ == "__main__":
    build_report()
