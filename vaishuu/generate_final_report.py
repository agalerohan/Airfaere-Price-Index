import os
import io
import sys
import docx
from PIL import Image as PILImage
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn
import win32com.client

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIGURES_DIR = os.path.join(BASE_DIR, "figures")
OUTPUT_DOCX = os.path.join(BASE_DIR, "final report.docx")
OUTPUT_PDF = os.path.join(BASE_DIR, "final report.pdf")


# ===========================================================================
# XML & Formatting Helpers (Strictly Compliant with Formatting Guidelines)
# ===========================================================================

def set_cell_background(cell, fill_hex):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)


def set_cell_margins(cell, top=90, bottom=90, left=130, right=130):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, borderless=False):
    tblPr = table._tbl.tblPr
    if borderless:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="none"/>'
            f'<w:bottom w:val="none"/>'
            f'<w:left w:val="none"/>'
            f'<w:right w:val="none"/>'
            f'<w:insideH w:val="none"/>'
            f'<w:insideV w:val="none"/>'
            f'</w:tblBorders>'
        )
    else:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="6" w:space="0" w:color="2D3748"/>'
            f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="1A202C"/>'
            f'<w:left w:val="single" w:sz="4" w:space="0" w:color="CBD5E0"/>'
            f'<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E0"/>'
            f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E0"/>'
            f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E0"/>'
            f'</w:tblBorders>'
        )
    tblPr.append(borders)


def prevent_row_split(row, is_header=False):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))
    if is_header:
        trPr.append(OxmlElement("w:tblHeader"))


def add_footer_page_number(section, align_right=True):
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if align_right else WD_ALIGN_PARAGRAPH.CENTER
    p.text = ""
    run = p.add_run()

    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")

    r = run._r
    r.append(fldChar1)
    r.append(instrText)
    r.append(fldChar2)
    r.append(fldChar3)
    run.font.name = "Times New Roman"
    run.font.size = Pt(11)


def set_section_page_number_type(section, is_roman=False, start_at=None):
    sectPr = section._sectPr
    pgNumType = OxmlElement("w:pgNumType")
    if is_roman:
        pgNumType.set(qn("w:fmt"), "romanLower")
    else:
        pgNumType.set(qn("w:fmt"), "decimal")
    if start_at is not None:
        pgNumType.set(qn("w:start"), str(start_at))
    sectPr.append(pgNumType)


def apply_base_page_setup(section):
    # A4 Size: 8.27 in x 11.69 in; Margins: Left 1.5 in, Right 1 in, Top 1 in, Bottom 1 in
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.left_margin = Inches(1.5)
    section.right_margin = Inches(1.0)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)


def configure_document_styles(doc):
    # Normal style: Times New Roman, 12 pt, Black
    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Times New Roman"
    style_normal.font.size = Pt(12)
    style_normal.font.color.rgb = RGBColor(0, 0, 0)

    # Heading 1 (Chapter Title): Times New Roman, 14 pt, Bold, Center
    h1 = doc.styles["Heading 1"]
    h1.font.name = "Times New Roman"
    h1.font.size = Pt(14)
    h1.font.bold = True
    h1.font.italic = False
    h1.font.color.rgb = RGBColor(0, 0, 0)
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1.paragraph_format.first_line_indent = Inches(0)
    h1.paragraph_format.space_before = Pt(12)
    h1.paragraph_format.space_after = Pt(14)
    h1.paragraph_format.line_spacing = 1.5
    h1.paragraph_format.keep_with_next = True

    # Heading 2 (Section Heading): Times New Roman, 12 pt, Bold, Left
    h2 = doc.styles["Heading 2"]
    h2.font.name = "Times New Roman"
    h2.font.size = Pt(12)
    h2.font.bold = True
    h2.font.italic = False
    h2.font.color.rgb = RGBColor(0, 0, 0)
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2.paragraph_format.first_line_indent = Inches(0)
    h2.paragraph_format.space_before = Pt(14)
    h2.paragraph_format.space_after = Pt(6)
    h2.paragraph_format.line_spacing = 1.5
    h2.paragraph_format.keep_with_next = True

    # Heading 3 (Sub-section Heading): Times New Roman, 12 pt, Italic, Left
    h3 = doc.styles["Heading 3"]
    h3.font.name = "Times New Roman"
    h3.font.size = Pt(12)
    h3.font.bold = False
    h3.font.italic = True
    h3.font.color.rgb = RGBColor(0, 0, 0)
    h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h3.paragraph_format.first_line_indent = Inches(0)
    h3.paragraph_format.space_before = Pt(10)
    h3.paragraph_format.space_after = Pt(4)
    h3.paragraph_format.line_spacing = 1.5
    h3.paragraph_format.keep_with_next = True


def add_p(doc, text, bold_prefix=None, align="justify", space_after=6, indent=True):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.first_line_indent = Inches(0.197) if indent else Inches(0)  # 0.5 cm = 0.197 in

    if align == "justify":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "left":
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    elif align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Times New Roman"
        r_pre.font.size = Pt(12)
        r_pre.font.bold = True

    r_body = p.add_run(text)
    r_body.font.name = "Times New Roman"
    r_body.font.size = Pt(12)
    return p


def add_chapter_title(doc, title_text):
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title_text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p


def add_section_heading(doc, heading_text):
    p = doc.add_paragraph(style="Heading 2")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(heading_text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p


def add_subsection_heading(doc, subheading_text):
    p = doc.add_paragraph(style="Heading 3")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(subheading_text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.font.italic = True
    run.font.bold = False
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p


def add_table_caption(doc, table_num, caption_text):
    # Formatting rule: Table caption above the table, Times New Roman, 12 pt, Bold, Left aligned
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(f"Table {table_num}: {caption_text}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.font.bold = True
    return p


def add_figure_caption(doc, fig_num, caption_text):
    # Formatting rule: Figure caption below the figure, Times New Roman, 12 pt, Normal, Center aligned
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run(f"Figure {fig_num}: {caption_text}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.font.bold = False
    return p


def add_equation(doc, eq_text, eq_num):
    # Formatting rule: Center aligned equation, right aligned number in parentheses, Times New Roman 12 pt
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, borderless=True)
    prevent_row_split(table.rows[0])

    col_widths = [Inches(4.95), Inches(0.82)]
    for i, w in enumerate(col_widths):
        table.columns[i].width = w
        table.rows[0].cells[i].width = w

    c1 = table.rows[0].cells[0]
    c2 = table.rows[0].cells[1]

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.line_spacing = 1.15
    p1.paragraph_format.space_before = Pt(4)
    p1.paragraph_format.space_after = Pt(4)
    p1.paragraph_format.first_line_indent = Inches(0)
    r1 = p1.add_run(eq_text)
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(12)
    r1.font.italic = True

    p2 = c2.paragraphs[0]
    p2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p2.paragraph_format.line_spacing = 1.15
    p2.paragraph_format.space_before = Pt(4)
    p2.paragraph_format.space_after = Pt(4)
    p2.paragraph_format.first_line_indent = Inches(0)
    r2 = p2.add_run(f"({eq_num})")
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(12)
    r2.font.bold = False

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(4)


def build_academic_table(doc, headers, data, col_widths=None, borderless=False):
    table = doc.add_table(rows=len(data) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, borderless=borderless)

    # Header Row
    hdr_row = table.rows[0]
    prevent_row_split(hdr_row, is_header=True)
    for idx, text in enumerate(headers):
        cell = hdr_row.cells[idx]
        if not borderless:
            set_cell_background(cell, "EDF2F7")
        set_cell_margins(cell, top=100, bottom=100, left=110, right=110)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if not borderless else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Inches(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

    # Data Rows
    for r_idx, row_data in enumerate(data):
        row = table.rows[r_idx + 1]
        prevent_row_split(row, is_header=False)
        bg_col = "FFFFFF" if (r_idx % 2 == 0 or borderless) else "F7FAFC"
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            if bg_col != "FFFFFF":
                set_cell_background(cell, bg_col)
            set_cell_margins(cell, top=80, bottom=80, left=110, right=110)
            p = cell.paragraphs[0]
            val_str = str(val)
            if borderless:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if c_idx == len(row_data) - 1 else WD_ALIGN_PARAGRAPH.LEFT
            elif len(val_str) <= 13 or val_str.startswith("₹") or val_str.endswith("%") or val_str.isdigit():
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(val_str)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
            if borderless and len(row_data) == 3 and row_data[0].endswith("."):
                r.font.bold = True

    if col_widths:
        for row in table.rows:
            for idx, w in enumerate(col_widths):
                row.cells[idx].width = Inches(w)

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(4)
    return table


def insert_figure(doc, img_rel_path, fig_num, caption_text, width_inches=5.65):
    img_path = os.path.join(FIGURES_DIR, img_rel_path)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    if os.path.exists(img_path):
        run = p.add_run()
        with PILImage.open(img_path) as im:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="PNG")
            buf.seek(0)
            run.add_picture(buf, width=Inches(width_inches))
    else:
        run = p.add_run(f"[Image file missing: {img_rel_path}]")
        run.font.italic = True
    return add_figure_caption(doc, fig_num, caption_text)


def add_code_block(doc, code_str):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Inches(5.75)
    cell = table.rows[0].cells[0]
    cell.width = Inches(5.75)
    set_cell_background(cell, "F8FAFC")
    set_cell_margins(cell, top=100, bottom=100, left=140, right=140)
    set_table_borders(table, borderless=False)

    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(code_str.strip())
    r.font.name = "Consolas"
    r.font.size = Pt(9.5)

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(6)


# ===========================================================================
# Main Report Generation Function
# ===========================================================================

def generate_report():
    print("Initializing complete final report generation...")
    doc = docx.Document()
    configure_document_styles(doc)

    # Section 1: Front Matter (Roman Numerals, different first page so Title Page has no footer number)
    sec_front = doc.sections[0]
    apply_base_page_setup(sec_front)
    sec_front.different_first_page_header_footer = True
    set_section_page_number_type(sec_front, is_roman=True, start_at=1)
    add_footer_page_number(sec_front, align_right=True)

    dbatu_logo_path = os.path.join(BASE_DIR, "dbatu_logo.png")
    csmss_logo_path = os.path.join(BASE_DIR, "csmss_logo.png")

    # -----------------------------------------------------------------------
    # FRONT PAGE 1: TITLE PAGE
    # -----------------------------------------------------------------------
    print("1. Adding Title Page...")
    p_uni = doc.add_paragraph()
    p_uni.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_uni.paragraph_format.line_spacing = 1.15
    p_uni.paragraph_format.space_before = Pt(0)
    p_uni.paragraph_format.space_after = Pt(6)
    p_uni.paragraph_format.first_line_indent = Inches(0)
    r = p_uni.add_run("Dr. Babasaheb Ambedkar Technological University, Lonere")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    if os.path.exists(dbatu_logo_path):
        p_dlogo = doc.add_paragraph()
        p_dlogo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_dlogo.paragraph_format.space_before = Pt(2)
        p_dlogo.paragraph_format.space_after = Pt(4)
        p_dlogo.paragraph_format.first_line_indent = Inches(0)
        p_dlogo.add_run().add_picture(dbatu_logo_path, width=Inches(1.05))

    p_rep = doc.add_paragraph()
    p_rep.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rep.paragraph_format.line_spacing = 1.25
    p_rep.paragraph_format.space_before = Pt(2)
    p_rep.paragraph_format.space_after = Pt(6)
    p_rep.paragraph_format.first_line_indent = Inches(0)
    r = p_rep.add_run("A\nSeminar & Mini-Project Report\non\n")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True
    r_tit = p_rep.add_run("“DEVELOPMENT OF AN AIRFARE PRICE INDEX FOR INDIA”")
    r_tit.font.name = "Times New Roman"
    r_tit.font.size = Pt(14)
    r_tit.font.bold = True
    r_tit.font.color.rgb = RGBColor(200, 0, 0)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.line_spacing = 1.25
    p_sub.paragraph_format.space_before = Pt(4)
    p_sub.paragraph_format.space_after = Pt(6)
    p_sub.paragraph_format.first_line_indent = Inches(0)
    r = p_sub.add_run(
        "Submitted in partial fulfillment of the requirements of the degree\n"
        "of Bachelor of Technology in Artificial Intelligence and Data Science\n"
        "by"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)

    # Candidate details from updated DOCX
    p_cand = doc.add_paragraph()
    p_cand.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cand.paragraph_format.line_spacing = 1.25
    p_cand.paragraph_format.space_before = Pt(4)
    p_cand.paragraph_format.space_after = Pt(6)
    p_cand.paragraph_format.first_line_indent = Inches(0)

    for line_txt in [
        "Mr. Rohan Agale (PRN No.: 25025331119955025)\n",
        "Ms. Vaishnavi Kharge (PRN No.: 2502533111995507)",
    ]:
        rc = p_cand.add_run(line_txt)
        rc.font.name = "Times New Roman"
        rc.font.size = Pt(12)
        rc.font.bold = True
        rc.font.color.rgb = RGBColor(200, 0, 0)

    p_guide = doc.add_paragraph()
    p_guide.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_guide.paragraph_format.line_spacing = 1.25
    p_guide.paragraph_format.space_before = Pt(4)
    p_guide.paragraph_format.space_after = Pt(6)
    p_guide.paragraph_format.first_line_indent = Inches(0)
    r_ug = p_guide.add_run("Under the guidance of\n")
    r_ug.font.name = "Times New Roman"
    r_ug.font.size = Pt(12)
    r_gn = p_guide.add_run("Prof. Karwande")
    r_gn.font.name = "Times New Roman"
    r_gn.font.size = Pt(12)
    r_gn.font.bold = True
    r_gn.font.color.rgb = RGBColor(200, 0, 0)

    if os.path.exists(csmss_logo_path):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(2)
        p_logo.paragraph_format.space_after = Pt(4)
        p_logo.paragraph_format.first_line_indent = Inches(0)
        p_logo.add_run().add_picture(csmss_logo_path, width=Inches(1.2))

    p_dept = doc.add_paragraph()
    p_dept.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_dept.paragraph_format.line_spacing = 1.25
    p_dept.paragraph_format.space_before = Pt(2)
    p_dept.paragraph_format.space_after = Pt(0)
    p_dept.paragraph_format.first_line_indent = Inches(0)
    r = p_dept.add_run(
        "Department of Artificial Intelligence and Data Science\n"
        "CSMSS\n"
        "Chh. Shahu College of Engineering,\n"
        "Chh. Sambhajinagar\n"
        "Academic Year: 2026 – 2027"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 2: THESIS APPROVAL CERTIFICATE
    # -----------------------------------------------------------------------
    print("2. Adding Thesis Approval Certificate...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(22)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("THESIS APPROVAL CERTIFICATE")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    p_tac = doc.add_paragraph()
    p_tac.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_tac.paragraph_format.line_spacing = 1.5
    p_tac.paragraph_format.first_line_indent = Inches(0.197)
    p_tac.paragraph_format.space_after = Pt(22)
    for txt, is_red_bold in [
        ("This is to certify that the research work embodied in this thesis entitled ", False),
        ("“DEVELOPMENT OF AN AIRFARE PRICE INDEX FOR INDIA”", True),
        (" has been carried out by ", False),
        ("Mr. Rohan Agale (PRN No.: 25025331119955025) and Ms. Vaishnavi Kharge (PRN No.: 2502533111995507)", True),
        (", students of CSMSS's Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar, and is hereby approved for the award of the degree of Bachelor of Technology in Artificial Intelligence and Data Science of Dr. Babasaheb Ambedkar Technological University, Lonere.", False),
    ]:
        rt = p_tac.add_run(txt)
        rt.font.name = "Times New Roman"
        rt.font.size = Pt(12)
        if is_red_bold:
            rt.font.bold = True
            rt.font.color.rgb = RGBColor(200, 0, 0)

    p_dt = doc.add_paragraph()
    p_dt.paragraph_format.line_spacing = 1.5
    p_dt.paragraph_format.space_before = Pt(8)
    p_dt.paragraph_format.space_after = Pt(30)
    p_dt.paragraph_format.first_line_indent = Inches(0)
    r = p_dt.add_run("Date: ___________________\nPlace: Chhatrapati Sambhajinagar")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)

    tbl_sig = doc.add_table(rows=1, cols=2)
    tbl_sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_sig, borderless=True)
    tbl_sig.columns[0].width = Inches(2.88)
    tbl_sig.columns[1].width = Inches(2.88)

    p1 = tbl_sig.rows[0].cells[0].paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.line_spacing = 1.3
    p1.paragraph_format.first_line_indent = Inches(0)
    r = p1.add_run(
        "Prof. Karwande\nGuide\nDepartment of Artificial Intelligence and\nData Science\n"
        "CSMSS Chh. Shahu College of\nEngineering, Kanchanwadi, Chhatrapati\nSambhajinagar"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)

    p2 = tbl_sig.rows[0].cells[1].paragraphs[0]
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.line_spacing = 1.3
    p2.paragraph_format.first_line_indent = Inches(0)
    r = p2.add_run(
        "Dr. S. R. Zanwar\nHOD\nDepartment of Artificial Intelligence and\nData Science\n"
        "CSMSS Chh. Shahu College of\nEngineering, Kanchanwadi, Chhatrapati\nSambhajinagar"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)

    p_ex = doc.add_paragraph()
    p_ex.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ex.paragraph_format.line_spacing = 1.5
    p_ex.paragraph_format.space_before = Pt(32)
    p_ex.paragraph_format.space_after = Pt(28)
    p_ex.paragraph_format.first_line_indent = Inches(0)
    r = p_ex.add_run("Examiners Name & Sign\n\n__________________________________")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)

    p_pr = doc.add_paragraph()
    p_pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pr.paragraph_format.line_spacing = 1.35
    p_pr.paragraph_format.space_before = Pt(12)
    p_pr.paragraph_format.space_after = Pt(0)
    p_pr.paragraph_format.first_line_indent = Inches(0)
    r = p_pr.add_run(
        "Dr. G. B. Dongre\nPrincipal\n"
        "CSMSS Chh. Shahu College of Engineering, Kanchanwadi,\n"
        "Chhatrapati Sambhajinagar"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 3: CERTIFICATE
    # -----------------------------------------------------------------------
    print("3. Adding Certificate...")
    if os.path.exists(dbatu_logo_path):
        p_clogo = doc.add_paragraph()
        p_clogo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_clogo.paragraph_format.space_before = Pt(2)
        p_clogo.paragraph_format.space_after = Pt(4)
        p_clogo.paragraph_format.first_line_indent = Inches(0)
        p_clogo.add_run().add_picture(dbatu_logo_path, width=Inches(0.95))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("CERTIFICATE")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    p_cert = doc.add_paragraph()
    p_cert.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cert.paragraph_format.line_spacing = 1.4
    p_cert.paragraph_format.first_line_indent = Inches(0.197)
    p_cert.paragraph_format.space_after = Pt(8)
    for txt, is_red_bold in [
        ("This is to certify that the research work embodied in this thesis entitled ", False),
        ("“DEVELOPMENT OF AN AIRFARE PRICE INDEX FOR INDIA”", True),
        (" has been carried out by ", False),
        ("Mr. Rohan Agale (PRN No.: 25025331119955025) and Ms. Vaishnavi Kharge (PRN No.: 2502533111995507)", True),
        (", studying at CSMSS's Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar, in partial fulfillment of the requirements for the award of the degree of Bachelor of Technology in the Department of Artificial Intelligence and Data Science of Dr. Babasaheb Ambedkar Technological University, Lonere.", False),
    ]:
        rt = p_cert.add_run(txt)
        rt.font.name = "Times New Roman"
        rt.font.size = Pt(12)
        if is_red_bold:
            rt.font.bold = True
            rt.font.color.rgb = RGBColor(200, 0, 0)

    add_p(
        doc,
        "This research work has been carried out under my guidance and supervision and is found satisfactory for the submission of the degree of Bachelor of Technology.",
        indent=True,
        space_after=10,
    )

    p_dt2 = doc.add_paragraph()
    p_dt2.paragraph_format.line_spacing = 1.35
    p_dt2.paragraph_format.space_before = Pt(4)
    p_dt2.paragraph_format.space_after = Pt(14)
    p_dt2.paragraph_format.first_line_indent = Inches(0)
    r = p_dt2.add_run("Date: ___________________\nPlace: Chhatrapati Sambhajinagar")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)

    tbl_cert = doc.add_table(rows=1, cols=2)
    tbl_cert.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_cert, borderless=True)
    tbl_cert.columns[0].width = Inches(2.88)
    tbl_cert.columns[1].width = Inches(2.88)

    p_cg = tbl_cert.rows[0].cells[0].paragraphs[0]
    p_cg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cg.paragraph_format.line_spacing = 1.25
    p_cg.paragraph_format.first_line_indent = Inches(0)
    r = p_cg.add_run(
        "Prof. Karwande\nGuide\nDepartment of Artificial Intelligence and\nData Science,\n"
        "CSMSS Chh. Shahu College of\nEngineering, Kanchanwadi, Chhatrapati\nSambhajinagar"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)

    p_ch = tbl_cert.rows[0].cells[1].paragraphs[0]
    p_ch.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ch.paragraph_format.line_spacing = 1.25
    p_ch.paragraph_format.first_line_indent = Inches(0)
    r = p_ch.add_run(
        "Dr. S. R. Zanwar,\nHOD\nDepartment of Artificial Intelligence and\nData Science,\n"
        "CSMSS Chh. Shahu College of\nEngineering, Kanchanwadi, Chhatrapati\nSambhajinagar"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)

    p_pr2 = doc.add_paragraph()
    p_pr2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_pr2.paragraph_format.line_spacing = 1.25
    p_pr2.paragraph_format.space_before = Pt(18)
    p_pr2.paragraph_format.space_after = Pt(0)
    p_pr2.paragraph_format.first_line_indent = Inches(0)
    r = p_pr2.add_run(
        "Dr. G. B. Dongre\nPrincipal\n"
        "CSMSS Chh. Shahu College of Engineering, Kanchanwadi,\n"
        "Chhatrapati Sambhajinagar"
    )
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 4: ACKNOWLEDGEMENT
    # -----------------------------------------------------------------------
    print("4. Adding Acknowledgement...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(18)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("ACKNOWLEDGEMENT")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    add_p(
        doc,
        "First and foremost, we would like to express our sincere gratitude to Almighty God for His divine blessings, wisdom, and strength throughout the journey and successful completion of this project work.",
        indent=True,
    )
    add_p(
        doc,
        "We take immense pride and honor in expressing our deepest indebtedness to our esteemed project guide, Prof. Karwande, for his invaluable guidance, continuous intellectual mentorship, inspiring feedback, and encouragement throughout every stage of this work. His critical insights and deep technical perspective were instrumental in formulating the research direction, refining data ingestion pipelines, and ensuring rigorous statistical validation.",
        indent=True,
    )
    add_p(
        doc,
        "We express our heartfelt gratitude to Dr. S. R. Zanwar, Head of the Department of Artificial Intelligence and Data Science, and Dr. G. B. Dongre, Principal of CSMSS Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar, for providing exceptional academic infrastructure, advanced computing laboratories, and an encouraging environment conducive to academic inquiry and innovation.",
        indent=True,
    )
    add_p(
        doc,
        "We also extend our sincere appreciation to all the faculty members and technical staff of the Department of Artificial Intelligence and Data Science for their constant support, administrative cooperation, and valuable academic advice throughout our B.Tech curriculum.",
        indent=True,
    )
    add_p(
        doc,
        "Our heartfelt gratitude goes to our beloved parents, family members, and friends for their unwavering moral support, sacrifices, and endless encouragement, which served as our greatest pillars of motivation during challenging research phases.",
        indent=True,
    )
    add_p(
        doc,
        "Finally, we convey our sincere regards to everyone who has directly or indirectly assisted us in the successful execution and documentation of this seminar and mini-project report.",
        indent=True,
    )

    p_stud = doc.add_paragraph()
    p_stud.paragraph_format.space_before = Pt(24)
    p_stud.paragraph_format.space_after = Pt(0)
    p_stud.paragraph_format.line_spacing = 1.35
    p_stud.paragraph_format.first_line_indent = Inches(0)
    p_stud.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p_stud.add_run("Rohan Agale\nVaishnavi Kharge\nThird Year (AI & DS)")
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.color.rgb = RGBColor(200, 0, 0)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 5: ABSTRACT & KEYWORDS (Incorporating User's Updated DOCX)
    # -----------------------------------------------------------------------
    print("5. Adding Abstract & Keywords...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(18)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("ABSTRACT")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    add_p(
        doc,
        "Airfare prices in India change frequently due to factors such as passenger demand, seasonal variations, airline pricing strategies, and advance-booking periods. These continuous fluctuations make it difficult for passengers, researchers, and businesses to understand how flight ticket prices vary over time. This project develops a prototype Airfare Price Index for selected domestic routes in India to systematically monitor, quantify, and analyse these price movements.",
        indent=True,
    )
    add_p(
        doc,
        "The system collects advertised one-way economy flight fare information from Google Flights using the authorized SerpApi service. It monitors five high-density domestic trunk routes: Delhi–Mumbai (DEL–BOM), Delhi–Bengaluru (DEL–BLR), Mumbai–Bengaluru (BOM–BLR), Delhi–Kolkata (DEL–CCU), and Bengaluru–Hyderabad (BLR–HYD). Fare observations are sampled across five standardized advance-booking periods: T+1, T+7, T+15, T+30, and T+45 days prior to departure, forming a 25-cell observation basket. The collected observations are validated through a 10-step data cleaning pipeline and stored in structured append-only CSV logs and SQLite-compatible tabular storage for reproducible analysis. Across active collection cycles through 1 November 2026, a total of 16,584 raw rows were processed into 12,400 valid records comprising 11,725 real SerpApi observations across 16 collection dates and 675 clearly labelled synthetic reference estimates across 27 uncollected dates, while 4,119 same-day snapshot duplicates and 65 incomplete rows were isolated in a rejection audit log.",
        indent=True,
    )
    add_p(
        doc,
        "Python, Pandas, and NumPy are utilized for data preprocessing, statistical aggregation, and index computation. The Airfare Price Index is calculated by comparing the representative median fare of the current period with the representative fare of the base period (18 October 2026 = 100.0) using the unweighted Jevons geometric mean formula, alongside a traffic-weighted prototype series built from 10,168,752 scheduled domestic passengers reported by the Directorate General of Civil Aviation (DGCA) for Calendar Year 2025. On 1 November 2026, the unweighted prototype index stood at 100.85 (+0.85% relative to base), tracking the DGCA traffic-weighted series with a correlation of r = 0.938 and a mean absolute divergence of 2.60 index points. The system also provides route-wise, airline-wise, flight-level price change, and advance-booking lead-time analyses. A Flask-based web dashboard displays the results interactively using charts, tables, multi-parameter filters, and one-click CSV exports.",
        indent=True,
    )
    add_p(
        doc,
        "The project demonstrates how high-frequency online airfare data can be transformed into transparent statistical indicators for understanding price trends and supporting travel-cost analysis. It is an academic prototype system and is not an official Government of India Consumer Price Index (CPI) calculation.",
        indent=True,
    )

    p_kw = doc.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(14)
    p_kw.paragraph_format.space_after = Pt(0)
    p_kw.paragraph_format.line_spacing = 1.5
    p_kw.paragraph_format.first_line_indent = Inches(0)
    r_kwh = p_kw.add_run("KEYWORDS: ")
    r_kwh.font.name = "Times New Roman"
    r_kwh.font.size = Pt(12)
    r_kwh.font.bold = True
    r_kwt = p_kw.add_run(
        "Airfare Price Index, Flight Fare Analysis, Python, SerpApi, Flask, Data Analysis, SQLite, Domestic Aviation, Jevons Geometric Mean, DGCA Passenger Traffic."
    )
    r_kwt.font.name = "Times New Roman"
    r_kwt.font.size = Pt(12)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 6: TABLE OF CONTENTS (Page numbers auto-populated via Word COM)
    # -----------------------------------------------------------------------
    print("6. Adding Table of Contents...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("TABLE OF CONTENTS")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    toc_headers = ["Sr. No.", "Title of Chapter", "Page No."]
    toc_data = [
        ["", "Thesis Approval Certificate", "ii"],
        ["", "Certificate", "iii"],
        ["", "Acknowledgement", "iv"],
        ["", "Abstract", "v"],
        ["", "List of Abbreviations", "viii"],
        ["", "List of Figures", "x"],
        ["", "List of Tables", "xi"],
        ["1.", "CHAPTER I – INTRODUCTION", "1"],
        ["1.1", "Overview", "1"],
        ["1.2", "Motivation", "2"],
        ["1.3", "Problem Definition", "3"],
        ["1.4", "Objectives", "3"],
        ["1.5", "Project Scope and Limitations", "4"],
        ["1.6", "Methodology of Problem Solving", "5"],
        ["1.7", "Organization of the Report", "5"],
        ["2.", "CHAPTER II – LITERATURE SURVEY", "7"],
        ["2.1", "Existing System", "7"],
        ["2.2", "Comparison of Existing Approaches", "10"],
        ["2.3", "Research Gap", "12"],
        ["2.4", "Proposed System", "13"],
        ["2.5", "Summary", "14"],
        ["3.", "CHAPTER III – METHODOLOGY", "15"],
        ["3.1", "Overview", "15"],
        ["3.2", "Problem Formulation", "15"],
        ["3.3", "System Architecture", "16"],
        ["3.4", "Data Collection", "18"],
        ["3.5", "Data Preprocessing", "20"],
        ["3.6", "Data Storage and Management", "22"],
        ["3.7", "Data Analysis", "24"],
        ["3.8", "Airfare Price Index Calculation", "25"],
        ["3.9", "Hardware and Software Requirements", "28"],
        ["3.10", "Flowchart and Algorithm", "30"],
        ["4.", "CHAPTER IV – RESULTS AND DISCUSSION", "34"],
        ["4.1", "Dataset Analysis", "34"],
        ["4.2", "Implementation Details", "37"],
        ["4.3", "Dashboard Design and Implementation", "39"],
        ["4.4", "Airfare Price Index Results", "41"],
        ["4.5", "Route-wise Analysis", "46"],
        ["4.6", "Airline-wise Analysis", "48"],
        ["4.7", "Advance-booking Analysis", "51"],
        ["4.8", "User Interface Screenshots", "53"],
        ["4.9", "Testing and Validation", "55"],
        ["4.10", "Challenges and Observations", "57"],
        ["5.", "CHAPTER V – CONCLUSION AND FUTURE SCOPE", "60"],
        ["5.1", "Conclusion", "60"],
        ["5.2", "Project Limitations", "61"],
        ["5.3", "Future Scope", "62"],
        ["5.4", "Applications", "63"],
        ["", "REFERENCES", "64"],
        ["", "APPENDICES", "67"],
        ["Appendix - I", "Important Source Code", "67"],
        ["Appendix - II", "Publications", "69"],
        ["Appendix - III", "Courses and Certifications", "69"],
        ["Appendix - IV", "Plagiarism Report", "70"],
    ]
    toc_table = build_academic_table(doc, toc_headers, toc_data, col_widths=[0.85, 4.12, 0.80], borderless=True)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 7: LIST OF ABBREVIATIONS
    # -----------------------------------------------------------------------
    print("7. Adding List of Abbreviations...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("LIST OF ABBREVIATIONS")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    abbrev_headers = ["SN", "Symbol", "Illustrations"]
    abbrev_data = [
        ["1", "API", "Application Programming Interface"],
        ["2", "ATF", "Aviation Turbine Fuel"],
        ["3", "BATU", "Dr. Babasaheb Ambedkar Technological University"],
        ["4", "BLR", "Kempegowda International Airport, Bengaluru (IATA Code)"],
        ["5", "BLS", "Bureau of Labor Statistics (United States)"],
        ["6", "BOM", "Chhatrapati Shivaji Maharaj International Airport, Mumbai / Byte Order Mark"],
        ["7", "CCU", "Netaji Subhas Chandra Bose International Airport, Kolkata (IATA Code)"],
        ["8", "CPI", "Consumer Price Index"],
        ["9", "CSV", "Comma-Separated Values"],
        ["10", "CY", "Calendar Year (January 1 – December 31)"],
        ["11", "DEL", "Indira Gandhi International Airport, New Delhi (IATA Code)"],
        ["12", "DGCA", "Directorate General of Civil Aviation, Government of India"],
        ["13", "EMSR", "Expected Marginal Seat Revenue"],
        ["14", "ER", "Entity-Relationship (Database Model)"],
        ["15", "GDS", "Global Distribution System"],
        ["16", "GUI", "Graphical User Interface"],
        ["17", "HOD", "Head of the Department"],
        ["18", "HTTP", "Hypertext Transfer Protocol"],
        ["19", "HYD", "Rajiv Gandhi International Airport, Hyderabad (IATA Code)"],
        ["20", "IATA", "International Air Transport Association"],
        ["21", "ILO", "International Labour Organization"],
        ["22", "IMF", "International Monetary Fund"],
        ["23", "INR", "Indian Rupee (ISO 4217 Currency Code)"],
        ["24", "ISO", "International Organization for Standardization"],
        ["25", "IST", "Indian Standard Time (UTC+05:30)"],
        ["26", "JSON", "JavaScript Object Notation"],
        ["27", "KPI", "Key Performance Indicator"],
        ["28", "LCC", "Low-Cost Carrier"],
        ["29", "MAD", "Mean Absolute Divergence"],
        ["30", "MoSPI", "Ministry of Statistics and Programme Implementation"],
        ["31", "NSO", "National Statistical Office, Government of India"],
        ["32", "ONS", "Office for National Statistics (United Kingdom)"],
        ["33", "OTA", "Online Travel Aggregator"],
        ["34", "PRN", "Permanent Registration Number"],
        ["35", "REST", "Representational State Transfer"],
        ["36", "SHA", "Secure Hash Algorithm (SHA-256)"],
        ["37", "T+N", "Advance Booking Window (Travel Date is N Days After Collection Date)"],
        ["38", "UI", "User Interface"],
    ]
    build_academic_table(doc, abbrev_headers, abbrev_data, col_widths=[0.6, 1.2, 3.97], borderless=True)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 8: LIST OF FIGURES
    # -----------------------------------------------------------------------
    print("8. Adding List of Figures...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("LIST OF FIGURES")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    fig_headers = ["SN.", "Title", "Page No."]
    fig_data = [
        ["3.1", "High-Level System Architecture Diagram of the Airfare Price Index Platform", "16"],
        ["3.2", "Automated Data Collection and Quota-Protected Ingestion Flowchart", "19"],
        ["3.3", "10-Step Data Preprocessing, Cleaning, and Audit Archive Flowchart", "21"],
        ["3.4", "Entity-Relationship and Relational Storage Schema Architecture", "22"],
        ["3.5", "Elementary Index Calculation and Passenger Weighting Workflow", "27"],
        ["3.6", "Flask Dashboard Application Workflow and Visualization Pipeline", "30"],
        ["4.1", "Dashboard Data Quality, 10-Step Cleaning Audit Trail, and 25-Cell Collection Coverage Matrix", "36"],
        ["4.2", "Main Dashboard Header, Multi-Parameter Filter Controls, and Executive Summary KPI Cards", "40"],
        ["4.3", "Prototype Airfare Price Index Trend Comparison Across 16 Real Collection Dates", "43"],
        ["4.4", "Dashboard Interactive Index Trend Visualization Comparing Real SerpApi Observations and Synthetic Reference Series", "44"],
        ["4.5", "Dashboard Official DGCA CY 2025 Aviation Context, Passenger Traffic Weights, and Route Share Distribution", "45"],
        ["4.6", "Median Airfare Comparison Across Five Target Domestic Corridors", "47"],
        ["4.7", "Dashboard Route-wise Latest Period Index Comparison and Multi-Period Route History Visualization", "48"],
        ["4.8", "Airline Observation Share Distribution on Monitored Domestic Corridors", "50"],
        ["4.9", "Dashboard Airline Fare Comparison and Repeated Flight-Level Price Change Analysis Panel", "51"],
        ["4.10", "Empirical Booking Lead-Time Curve Across Advance Horizons (T+1 to T+45)", "52"],
        ["4.11", "Dashboard Cleaned Individual Flight Fare Observations Table with Search Filters and CSV Export", "54"],
    ]
    lof_table = build_academic_table(doc, fig_headers, fig_data, col_widths=[0.75, 4.22, 0.80], borderless=True)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 9: LIST OF TABLES
    # -----------------------------------------------------------------------
    print("9. Adding List of Tables...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.first_line_indent = Inches(0)
    r = p.add_run("LIST OF TABLES")
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.font.bold = True

    tbl_headers = ["Table No.", "Title", "Page No."]
    tbl_data = [
        ["2.1", "Comprehensive Literature Survey Summary and Methodological Comparison", "10"],
        ["2.2", "Operational Comparison of Existing Airfare Monitoring Approaches and Proposed System", "11"],
        ["3.1", "Target Domestic Corridors and Advance-Booking Window Matrix Specifications", "18"],
        ["3.2", "Data Dictionary and Storage Field Specifications", "23"],
        ["3.3", "Hardware Requirements Specification", "28"],
        ["3.4", "Software Requirements and Framework Specifications", "29"],
        ["3.5", "Technology Stack Components and Architectural Roles", "29"],
        ["3.6", "Automated Pipeline Execution Stages and Output Artifacts", "31"],
        ["4.1", "Dataset Ingestion, 10-Step Cleaning Audit, and Reconciliation Summary", "35"],
        ["4.2", "Cleaned Real Observation Coverage Across the 25 Route-by-Booking-Window Basket Cells", "35"],
        ["4.3", "Empirical Daily Airfare Price Index Trajectory (Unweighted Baseline vs. DGCA Traffic-Weighted Prototype)", "42"],
        ["4.4", "Weekly and Monthly Aggregated Airfare Price Index Series", "43"],
        ["4.5", "Official CY 2025 DGCA Scheduled Domestic Passenger Traffic and Basket Weights", "45"],
        ["4.6", "Descriptive Fare Statistics and Latest Period Route Index Across Monitored Domestic Trunk Corridors", "46"],
        ["4.7", "Airline Carrier Observation Share and Fare Distribution Across Monitored Routes", "49"],
        ["4.8", "Flight-Level Repeated Price Change Summary Across Comparable Flight Pairs", "49"],
        ["4.9", "Advance-Booking Window Lead-Time Fare Dynamics and Yield Metrics", "52"],
        ["4.10", "Summary of Implemented Dashboard Modules, Interactive Controls, and CSV Export Endpoints", "54"],
        ["4.11", "Graphical User Interface (GUI) Usability and Responsiveness Validation", "55"],
        ["4.12", "Functional, Data Quality, and Security Verification Test Cases", "56"],
        ["4.13", "Consolidated Summary of Empirical Findings and Prototype Index Performance", "59"],
    ]
    lot_table = build_academic_table(doc, tbl_headers, tbl_data, col_widths=[0.85, 4.12, 0.80], borderless=True)

    # =======================================================================
    # SECTION 2: MAIN REPORT BODY (Arabic Numerals starting at 1)
    # =======================================================================
    sec_main = doc.add_section()
    apply_base_page_setup(sec_main)
    sec_main.different_first_page_header_footer = False
    set_section_page_number_type(sec_main, is_roman=False, start_at=1)
    add_footer_page_number(sec_main, align_right=True)

    # -----------------------------------------------------------------------
    # CHAPTER I – INTRODUCTION
    # -----------------------------------------------------------------------
    print("Writing Chapter I – Introduction...")
    add_chapter_title(doc, "CHAPTER I – INTRODUCTION")

    add_section_heading(doc, "1.1 Overview")
    add_p(
        doc,
        "In modern market economies, reliable, timely, and granular macroeconomic indicators are vital for monetary policy formulation, economic planning, and consumer welfare assessment. Among macroeconomic metrics, the Consumer Price Index (CPI) serves as the primary benchmark for measuring headline inflation, guiding interest rate decisions by central banks, and governing cost-of-living adjustments across public and private sectors [1], [2]. In India, the official CPI is compiled and published monthly by the National Statistical Office (NSO) under the Ministry of Statistics and Programme Implementation (MoSPI). Traditionally, CPI compilation relies upon physical field surveys conducted by statistical investigators who visit designated brick-and-mortar retail outlets across rural and urban markets to record transaction prices for a standardized market basket of goods and services.",
    )
    add_p(
        doc,
        "While physical market surveys remain effective for tangible consumer staples with sticky pricing—such as food grains, clothing, and household utilities—they are fundamentally ill-suited for digitally transacted services characterized by high-frequency price volatility. Over the past two decades, the civil aviation sector in India has emerged as one of the fastest-expanding commercial aviation markets globally, driven by rising disposable incomes, rapid urbanization, expanding airport infrastructure under regional connectivity schemes, and the proliferation of low-cost carriers (LCCs) [5]. Passenger air travel has transitioned from an elite luxury to an essential mode of intercity transport.",
    )
    add_p(
        doc,
        "Crucially, commercial airline tariffs do not operate on fixed price tags. Instead, airlines rely on automated algorithmic revenue management and dynamic pricing engines [3], [4]. Under these systems, airfares fluctuate continuously based on real-time seat inventory depletion, passenger demand elasticity, route-specific competitive intensity, seasonal demand surges, and, most prominently, the advance-booking lead time (the number of days between ticket reservation and flight departure). A flight ticket purchased 24 hours prior to departure (T+1) can cost substantially more than the identical seat reserved two to six weeks in advance (T+15 to T+45). Consequently, traditional monthly statistical surveys that capture a single periodic price quote miss the intricate intraday and lead-time dynamics of airfares, motivating the development of an automated digital Airfare Price Index for India.",
    )

    add_section_heading(doc, "1.2 Motivation")
    add_p(
        doc,
        "The primary motivation for this project stems from four practical and methodological considerations observed in domestic airfare analysis and price statistics:",
    )
    add_p(
        doc,
        "High-Frequency Price Volatility in Indian Aviation: Commercial airfares change daily and vary across booking windows, making it difficult for passengers, corporate travel planners, and policymakers to assess whether overall ticket prices are rising or falling over time without a structured benchmark.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "Global Transition Toward Digital and Web-Based Price Indices: International statistical agencies—including the US Bureau of Labor Statistics (BLS) [11] and the UK Office for National Statistics (ONS) [12]—alongside academic initiatives such as the Billion Prices Project [6], have demonstrated that online price collection enables high-frequency inflation monitoring at low operational cost.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "Need for Advance-Booking Window Normalization: Comparing a last-minute ticket on one day with an advance-purchase ticket on another confounds genuine price movement with booking-horizon effects [7]. A rigorous index must hold the route and advance-booking window constant across periods.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Transparent Reproducibility and Provenance Separation: Academic prototypes must strictly separate genuine live price observations from synthetic gap-filling estimates and evaluate how official passenger traffic weights from the Directorate General of Civil Aviation (DGCA) [5] influence aggregate index movements.",
        bold_prefix="4. ",
    )

    add_section_heading(doc, "1.3 Problem Definition")
    add_p(
        doc,
        "The core problem addressed in this project is formally defined as follows: To design, implement, and validate an automated computational pipeline and interactive web platform capable of collecting advertised one-way economy domestic airfares across major Indian city pairs and standardized advance-booking horizons, enforcing strict data validation and deduplication rules, computing daily, weekly, and monthly Airfare Price Index series relative to a documented base period using the Jevons geometric mean formula, evaluating route-volume sensitivity using official DGCA passenger traffic statistics, and presenting the resulting analytics through a Flask web dashboard and REST API.",
    )

    add_section_heading(doc, "1.4 Objectives")
    add_p(
        doc,
        "To systematically address the problem definition, the project is structured around six measurable engineering and analytical objectives:",
    )
    add_p(
        doc,
        "Automated Multi-Window Data Ingestion: Build a quota-protected collection module utilizing the SerpApi Google Flights engine to sample one-way economy fares in Indian Rupees (INR) across five domestic trunk routes (DEL–BOM, DEL–BLR, BOM–BLR, DEL–CCU, and BLR–HYD) and five advance-booking windows (T+1, T+7, T+15, T+30, and T+45), forming 25 market cells per run.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "Immutable Storage and Provenance Tracking: Store every raw observation in an append-only schema with deterministic SHA-256 identifiers, atomic file replacement, and explicit provenance tags distinguishing real SerpApi observations from synthetic interpolation estimates.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "10-Step Data Validation and Deduplication: Implement an automated cleaning pipeline that checks critical fields, ISO date chronology, positive numeric INR fares, IATA airport codes, configured route/window whitelists, and same-day snapshot duplicates, archiving all rejected records with reasons in a separate audit file.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Elementary Jevons Price Index Construction: Compute representative cell medians and aggregate them into daily, weekly, and monthly index series anchored to a verified 100% coverage base period (18 October 2026 = 100.0) using the unweighted Jevons geometric mean formula.",
        bold_prefix="4. ",
    )
    add_p(
        doc,
        "Official DGCA Traffic Weighting and Sensitivity Analysis: Ingest 12 months of official Calendar Year 2025 DGCA city-pair passenger traffic data (10,168,752 passengers) to construct a traffic-weighted prototype index and quantify its correlation and divergence against the unweighted baseline.",
        bold_prefix="5. ",
    )
    add_p(
        doc,
        "Interactive Flask Web Dashboard and Testing Suite: Deploy a Flask 3.1 web dashboard and JSON/CSV API displaying KPI summary cards, index trends, route-wise and airline-wise comparisons, flight-level price changes, advance-booking curves, and filterable observation tables, backed by an offline unit test suite.",
        bold_prefix="6. ",
    )

    add_section_heading(doc, "1.5 Project Scope and Limitations")
    add_p(
        doc,
        "Project Scope: The implemented system covers five major domestic trunk corridors in India: Delhi to Mumbai (DEL–BOM), Delhi to Bengaluru (DEL–BLR), Mumbai to Bengaluru (BOM–BLR), Delhi to Kolkata (DEL–CCU), and Bengaluru to Hyderabad (BLR–HYD). For each route, advertised one-way economy fares for a single adult traveller are collected across five fixed advance-booking horizons: T+1 (1 day ahead), T+7 (7 days ahead), T+15 (15 days ahead), T+30 (30 days ahead), and T+45 (45 days ahead). The scope includes automated ingestion via SerpApi, optional labelled synthetic gap-filling for reference visualization, 10-step data cleaning, descriptive route/airline/window analytics, daily/weekly/monthly index compilation, DGCA CY 2025 passenger-share weighting, a Flask dashboard with CSV exports, and 95 automated unit tests.",
    )
    add_p(
        doc,
        "Academic Prototype Disclaimer and Limitations: This system is an academic mini-project prototype developed for educational and research purposes. It is not an official Consumer Price Index published by the Government of India, and it is not endorsed by or connected to MoSPI, the National Statistical Office (NSO), the Reserve Bank of India (RBI), or the DGCA. All live airfare observations originate from a single source—Google Flights search results accessed through SerpApi—and represent offered (advertised) fares rather than completed ticket sales or proprietary airline transaction records. Furthermore, while official DGCA CY 2025 passenger traffic counts are integrated for route-weight sensitivity analysis, external fare back-testing against official DGCA fare data remains pending until an official reference fare dataset is supplied.",
    )

    add_section_heading(doc, "1.6 Methodology of Problem Solving")
    add_p(
        doc,
        "The problem is solved through a modular, seven-stage pipeline orchestrated by the central runner (update_project.py). First, the collector queries SerpApi for all 25 route-by-window combinations after verifying available API quota and appends raw observations atomically to disk. Second, the optional gap-filling module generates linear interpolation estimates for uncollected calendar dates, tagging them strictly as SYNTHETIC_INTERPOLATED so they can never contaminate the real-only index. Third, the 10-step cleaning module validates field completeness, date arithmetic, and currency rules while isolating same-day cached duplicates into an audit log. Fourth, the analysis engine computes route, airline, booking-window, and repeated flight price-change statistics. Fifth, the index engine calculates cell medians and applies the Jevons geometric mean formula relative to the base period (2026-10-18 = 100). Sixth, the backtest/weighting module applies CY 2025 DGCA passenger shares to produce a traffic-weighted prototype index. Seventh, the Flask application serves the interactive dashboard, REST JSON endpoints, and UTF-8 BOM CSV exports.",
    )

    add_section_heading(doc, "1.7 Organization of the Report")
    add_p(
        doc,
        "The remainder of this report is organized as follows: Chapter II presents a comprehensive literature survey of existing CPI compilation frameworks, airline revenue management models, web-scraped price index research, comparative tables, and identified research gaps. Chapter III details the system methodology, mathematical problem formulation, six-layer architecture, data collection, 10-step preprocessing, storage schema, index calculation formulas, hardware/software specifications, flowcharts, and algorithms. Chapter IV provides a thorough discussion of the empirical results, dataset reconciliation (16,584 raw and 12,400 cleaned rows), index trajectories, route-wise, airline-wise, and advance-booking analyses, actual project desktop screenshots, unit test validation, and operational observations. Chapter V summarizes the conclusions, project limitations, future scope, and practical applications, followed by IEEE references and appendices.",
    )

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER II – LITERATURE SURVEY
    # -----------------------------------------------------------------------
    print("Writing Chapter II – Literature Survey...")
    add_chapter_title(doc, "CHAPTER II – LITERATURE SURVEY")

    add_section_heading(doc, "2.1 Existing System")
    add_p(
        doc,
        "To establish a solid theoretical and engineering foundation for the Airfare Price Index platform, a systematic review of foundational research papers, statistical agency manuals, and empirical aviation pricing studies was conducted across four thematic areas: consumer price index theory, airline dynamic revenue management, online and web-scraped price measurement, and domestic aviation market structure. The key surveyed works are reviewed below:",
    )
    add_p(
        doc,
        "ILO, IMF, OECD, Eurostat, UN, and World Bank (2020) – 'Consumer Price Index Manual: Concepts and Methods' [1]: This international manual establishes the axiomatic and economic foundations for official price index compilation. At the elementary aggregate level where individual item expenditure weights are unavailable, the manual recommends the Jevons index (geometric mean of price relatives) over arithmetic formulations (Carli and Dutot) because the Jevons index satisfies time reversal, circularity (transitivity), and commensurability axioms. The present project directly adopts the Jevons formulation over route-by-window cell medians.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "MoSPI, Government of India (2015) – 'Consumer Price Index: Base 2012=100 – Concepts, Sources and Methods' [2]: This official technical document outlines India's national CPI methodology across urban and rural markets. While robust for physical retail commodities, fixed monthly survey schedules cannot capture intraday or advance-window airfare variability, motivating high-frequency digital supplementary indicators.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "Belobaba (1989) – 'Application of a Probabilistic Decision Model to Airline Seat Inventory Control' [3]: This seminal paper introduced the Expected Marginal Seat Revenue (EMSR) framework, demonstrating how airlines partition cabin capacity into nested fare buckets and close lower-priced buckets as departure approaches. EMSR explains the steep fare escalation observed in close-in booking windows such as T+1.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Talluri and van Ryzin (2004) – 'The Theory and Practice of Revenue Management' [4]: This comprehensive monograph formalizes dynamic pricing, network revenue management, and booking-horizon arrival processes in commercial aviation. It establishes that ticket prices are non-stationary functions of remaining seat capacity and days to departure, requiring fixed lead-time stratification (T+N) when constructing temporal price indices.",
        bold_prefix="4. ",
    )
    add_p(
        doc,
        "Etzioni, Knoblock, Tuchinda, and Yates (2003) – 'To Buy or Not to Buy: Mining Airfare Data to Minimize Ticket Purchase Price' [17]: One of the earliest empirical studies to collect online airfare quotes over multiple advance horizons. While their rule-learning system helped consumers time ticket purchases, it was designed for individual purchase advice rather than macro-level index construction.",
        bold_prefix="5. ",
    )
    add_p(
        doc,
        "Cavallo and Rigobon (2016) – 'The Billion Prices Project: Using Online Prices for Measurement and Research' [6] and Cavallo (2018) [18]: These landmark studies demonstrated that daily online price collection can complement official CPI statistics and reveal high-frequency price dynamics. They emphasize strict data cleaning, provenance tracking, and transparent handling of missing observations.",
        bold_prefix="6. ",
    )
    add_p(
        doc,
        "Alderighi, Cento, and Nijkamp (2012) – 'Competition in European Aviation: Pricing Strategies and Market Structure' [7]: This empirical study analyses how carrier competition and advance-booking lead times jointly shape fare distributions across full-service and low-cost airlines, supporting the inclusion of both route-wise and airline-wise breakdown modules in airfare monitoring systems.",
        bold_prefix="7. ",
    )
    add_p(
        doc,
        "US Bureau of Labor Statistics (2022) [11] and UK Office for National Statistics (2021) [12]: These methodological papers document how national statistical offices stratified airfare sampling by route and advance-booking horizon and evaluated web-scraped airfare indices using geometric aggregation and traffic weights.",
        bold_prefix="8. ",
    )
    add_p(
        doc,
        "Diewert (1995) – 'Axiomatic and Economic Approaches to Elementary Price Indexes' [13]: Provides the rigorous mathematical proof that the unweighted geometric mean (Jevons) avoids the upward bias of the Carli arithmetic mean of price relatives and the unit-scale sensitivity of the Dutot ratio of arithmetic means.",
        bold_prefix="9. ",
    )
    add_p(
        doc,
        "Directorate General of Civil Aviation (DGCA) (2026) – 'City-Pair Scheduled Domestic Passenger Traffic Statistics (CY 2025)' [5]: Official monthly civil aviation traffic reports recording scheduled domestic passenger volumes across Indian city pairs, providing an authoritative empirical basis for weighting trunk routes in a prototype index.",
        bold_prefix="10. ",
    )

    add_section_heading(doc, "2.2 Comparison of Existing Approaches")
    add_p(
        doc,
        "To synthesize the surveyed literature and contrast existing airfare monitoring paradigms with the implemented platform, Table 2.1 summarizes the methodological contributions and limitations of key research works, while Table 2.2 compares traditional CPI surveys, commercial OTAs, international statistical pilots, and the proposed Airfare Price Index prototype across core operational dimensions.",
    )

    add_table_caption(doc, "2.1", "Comprehensive Literature Survey Summary and Methodological Comparison")
    lit_headers = ["Author & Year", "Research Focus", "Methodology", "Dataset / Scope", "Key Strengths", "Identified Limitations"]
    lit_data = [
        ["DGCA India [1] (2026)", "Scheduled Domestic Traffic Statistics", "Monthly City-Pair Passenger Reporting", "Indian Domestic Aviation Network (10.17M Pax)", "Authoritative CY 2025 city-pair passenger volumes", "Publishes traffic counts, not daily price indices"],
        ["Knížat [5] (2023)", "Web-Scraped Data in Consumer Price Indices", "Stratified Web Price Collection & Quality Filtering", "European & National CPI Web Price Quotes", "Formalizes quality control & deduplication for scraped CPI data", "Requires route-specific aviation domain pipeline"],
        ["U.S. BLS [6] (2022)", "Official CPI Airline Fare Measurement", "Stratified Route × Advance Window Sampling", "U.S. Domestic & International Flight Quotes", "Validates fixed booking-window stratification in official CPI", "Proprietary agency pipeline; not for Indian routes"],
        ["U.K. ONS [9] (2021)", "Experimental Web-Scraped Airfare Indices", "Automated Online Fare Collection & Jevons Index", "U.K. Domestic & Outbound Airfares", "Demonstrates Jevons geometric aggregation on scraped fares", "Experimental U.K. scope; excludes Indian domestic carriers"],
        ["ILO / IMF et al. [10] (2020)", "International CPI Manual & Index Theory", "Jevons Elementary & Laspeyres Aggregation", "National Statistical Offices Worldwide", "Global standard for elementary & weighted price indices", "Methodological manual; does not provide software implementation"],
        ["Selçuk & Avşar [12] (2019)", "Dynamic Pricing in Airline Revenue Management", "Stochastic Dynamic Programming & Markov Chains", "Multi-Period Airline Seat Inventory", "Models optimal intertemporal fare adjustments over booking horizons", "Theoretical revenue model; does not compile a price index"],
        ["Escobari et al. [13] (2019)", "Dynamic Price Discrimination in Airlines", "Empirical Panel Econometrics Across Advance Days", "U.S. City-Pair Ticket Price Panels", "Separates advance-booking lead-time effects from capacity scarcity", "Static econometric study; no real-time collection dashboard"],
        ["Wittman & Belobaba [14] (2019)", "Dynamic Airline Pricing Mechanisms", "Definitional Taxonomy & Assortment Optimization", "Commercial Airline Fare Structures", "Clarifies discrete fare bucket vs. continuous dynamic pricing", "Focuses on airline yield management rather than inflation tracking"],
        ["Uriarte et al. [15] (2019)", "Web-Scraped Online Consumer Price Index", "Automated Daily Web Scraping (‘IPC Online’)", "Online Retail & Consumer Basket Quotes", "Demonstrates real-time daily online CPI tracking", "Focused on general retail basket rather than Indian aviation"],
        ["Cavallo [16] (2018)", "Scraped Data and Sticky Prices in Official CPI", "High-Frequency Online Price Microdata Analysis", "Multi-Country Online Retailer Databases", "Quantifies measurement bias from low-frequency sampling & gaps", "Requires strict separation of real vs. interpolated observations"],
        ["Cavallo & Rigobon [18] (2016)", "Billion Prices Project Online CPI", "Daily Web Data Collection & Indexation", "Multi-Country Online Retail Data", "High-frequency daily inflation tracking at low cost", "Focused primarily on retail goods, not Indian airfares"],
        ["MoSPI India [19] (2015)", "Official Indian Consumer Price Index", "Periodic Physical Field Surveys (Base 2012=100)", "All-India Urban & Rural Retail Basket", "Authoritative national macroeconomic inflation benchmark", "Monthly survey frequency cannot capture daily T+N fare jumps"],
        ["Alderighi et al. [20] (2012)", "Airline Pricing & Advance Booking Windows", "Panel Regression Across Advance Days", "European City-Pair Full-Service & LCC Fares", "Quantifies J-curve booking profile & carrier dispersion", "Static panel study; no live index dashboard"],
        ["Talluri & van Ryzin [22] (2004)", "Theory & Practice of Revenue Management", "Dynamic Capacity Control & Network Optimization", "Commercial Airline Reservation Systems", "Formalizes booking-horizon arrival & fare class dynamics", "Monograph on airline revenue; no CPI software pipeline"],
        ["Etzioni et al. [23] (2003)", "Airfare Data Mining for Consumers", "Automated Web Polling & Rule Mining", "12,000+ Online Flight Price Quotes", "Demonstrates feasibility of automated multi-window fare tracking", "Consumer buy/wait advice; no base-period price index"],
        ["Diewert [24] (1995)", "Elementary Price Index Theory", "Axiomatic Test Approach (Jevons vs. Carli/Dutot)", "Elementary Price Relatives", "Proves time-reversal and transitivity of Jevons geometric mean", "Theoretical framework; requires domain data pipeline"],
        ["Belobaba [25] (1989)", "Airline Seat Inventory Control", "Probabilistic EMSR Nested Bucket Model", "Commercial Airline Reservations", "Explains close-in fare jumps as low-fare buckets close", "Focuses on carrier revenue, not consumer price indexation"],
    ]
    build_academic_table(doc, lit_headers, lit_data, col_widths=[0.95, 0.95, 1.0, 0.90, 0.98, 0.99])

    add_table_caption(doc, "2.2", "Operational Comparison of Existing Airfare Monitoring Approaches and Proposed System")
    cmp_headers = ["Operational Dimension", "Traditional MoSPI CPI", "Commercial OTAs", "International Pilots (BLS/ONS)", "Proposed Prototype System"]
    cmp_data = [
        ["Data Collection Mode", "Manual periodic field survey forms", "Proprietary GDS / consumer search", "Agency web scrapers & GDS feeds", "Authorized SerpApi Google Flights API"],
        ["Sampling Frequency", "Monthly (single point-in-time)", "On-demand per user query", "Daily to weekly automated runs", "Daily automated schedule (12:00 IST)"],
        ["Booking Window Control", "Single unspecified advance horizon", "User-selected arbitrary travel dates", "Fixed advance horizons (e.g. T+14, T+30)", "5 Fixed Windows (T+1, T+7, T+15, T+30, T+45)"],
        ["Representative Cell Price", "Single observed quote or mean", "Lowest/sorted display price", "Cell median or geometric mean", "Statistical median per route-window cell"],
        ["Elementary Aggregation", "Arithmetic average of relatives", "None (transactional search only)", "Jevons geometric mean", "Jevons geometric mean (Base 2026-10-18 = 100)"],
        ["Route Traffic Weighting", "Historical household expenditure survey", "None", "Route expenditure / passenger shares", "Official DGCA CY 2025 traffic (10.17M pax)"],
        ["Provenance & Auditability", "Internal agency survey records", "Opaque dynamic caching", "Internal statistical logs", "10-step cleaning audit + real/synthetic separation"],
        ["User Interface & Export", "Monthly static PDF bulletins", "Booking checkout interface", "Periodic research spreadsheets", "Interactive Flask dashboard + 7 CSV exports"],
    ]
    build_academic_table(doc, cmp_headers, cmp_data, col_widths=[1.05, 1.15, 1.15, 1.20, 1.22])

    add_section_heading(doc, "2.3 Research Gap")
    add_p(
        doc,
        "A synthesis of the surveyed literature and existing operational systems reveals four specific research and implementation gaps in the context of Indian domestic aviation:",
    )
    add_p(
        doc,
        "Absence of an Open High-Frequency Indian Airfare Index: Official Indian inflation statistics aggregate transportation into broad monthly categories, providing no open, daily or weekly index dedicated to tracking domestic airfare movements across major metropolitan trunk routes.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "Fragility and Compliance Risks of Direct HTML Scraping: Student and academic projects that attempt to scrape airline or OTA web pages directly using headless browsers face frequent anti-bot blocks, CAPTCHA gates, broken DOM selectors, and terms-of-service issues, lacking a stable, quota-checked API ingestion architecture.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "Confounding of Advance-Booking Windows and Same-Day Caching: Unstratified fare collection mixes last-minute and advance-purchase tickets and fails to deduplicate cached API responses collected on the same calendar day, distorting calculated price changes.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Lack of Integrated DGCA Volume Sensitivity and Provenance Separation: Existing academic prototypes rarely combine real-time fare collection with official DGCA city-pair passenger weights or maintain strict architectural separation between real observations and synthetic gap-filling reference series.",
        bold_prefix="4. ",
    )

    add_section_heading(doc, "2.4 Proposed System")
    add_p(
        doc,
        "To bridge these gaps, the proposed system implements an end-to-end, reproducible Airfare Price Index prototype for India. Live one-way economy fares are collected daily through the SerpApi Google Flights API across five domestic trunk routes (DEL–BOM, DEL–BLR, BOM–BLR, DEL–CCU, and BLR–HYD) and five advance-booking windows (T+1, T+7, T+15, T+30, and T+45), guarded by automated quota pre-checks and exponential backoff retries. Raw records are stored in an append-only schema using atomic file writes and processed through a 10-step validation and deduplication pipeline that logs every rejected row with its exact reason.",
    )
    add_p(
        doc,
        "Representative cell fares are computed using the statistical median to suppress luxury/business-class outliers and aggregated into daily, weekly, and monthly indices using the unweighted Jevons geometric mean formula anchored to 18 October 2026 = 100.0. Missing collection dates are optionally bridged in a separate reference series using labelled linear interpolation without ever entering the real-only index. In addition, 12 months of official CY 2025 DGCA passenger traffic data (10,168,752 passengers) are integrated to compute a traffic-weighted prototype index. The complete analysis is served through a Flask 3.1 web dashboard and JSON/CSV API.",
    )

    add_section_heading(doc, "2.5 Summary")
    add_p(
        doc,
        "In summary, the literature establishes that airfares are highly dynamic, lead-time dependent prices that require stratified sampling by route and advance-booking horizon, outlier-resistant cell medians, and Jevons geometric aggregation. By combining authorized SerpApi Google Flights ingestion, 10-step data cleaning with snapshot deduplication, official DGCA CY 2025 passenger weighting, and an interactive Flask visualization dashboard, the proposed system delivers a transparent, methodologically sound academic prototype.",
    )

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER III – METHODOLOGY
    # -----------------------------------------------------------------------
    print("Writing Chapter III – Methodology...")
    add_chapter_title(doc, "CHAPTER III – METHODOLOGY")

    add_section_heading(doc, "3.1 Overview")
    add_p(
        doc,
        "This chapter presents the mathematical formulation, system architecture, data ingestion workflow, 10-step preprocessing rules, storage schema, index compilation methodology, hardware/software specifications, and core algorithms of the Airfare Price Index platform. Each pipeline stage is implemented as an independent, testable Python module reading centralized settings from config.py and writing auditable artifacts via storage.py.",
    )

    add_section_heading(doc, "3.2 Problem Formulation")
    add_p(
        doc,
        "Let R = {r_1, r_2, ..., r_M} denote the set of M = 5 monitored domestic city-pair routes, where each route r = (O_r, D_r) represents a directional origin-destination pair of IATA airports. Let W = {w_1, w_2, ..., w_K} denote the set of K = 5 standardized advance-booking windows, where each window w_k corresponds to an advance lead time of N_k in {1, 7, 15, 30, 45} calendar days prior to departure. The Cartesian product C = R x W defines the fixed basket of M x K = 25 route-by-window market cells.",
    )
    add_p(
        doc,
        "On any collection date t (measured in Indian Standard Time, Asia/Kolkata), querying Google Flights via SerpApi for basket cell c = (r, w_k) yields a set of n_{c,t} validated and deduplicated one-way economy flight fare observations, as expressed in Equation (3.1):",
    )
    add_equation(doc, "F_{c,t} = { f_{1,c,t}, f_{2,c,t}, ..., f_{n_{c,t},c,t} }", "3.1")
    add_p(
        doc,
        "where f_{i,c,t} > 0 denotes the advertised total one-way economy fare in Indian Rupees (INR) for the i-th flight itinerary on route r departing on travel date D_{t,k} = t + N_k days. Because flight fare distributions exhibit strong positive skewness caused by multi-stop connections and last-seat full-fare buckets, the representative fare P_{c,t} for cell c in period t is formulated as the statistical median of the observed fares, as defined in Equation (3.2):",
    )
    add_equation(doc, "P_{c,t} = median(F_{c,t}) = median({ f_{1,c,t}, f_{2,c,t}, ..., f_{n_{c,t},c,t} })", "3.2")
    add_p(
        doc,
        "To prevent noisy estimates from sparse cells, a basket cell c is admitted into the index calculation for period t if and only if its cleaned observation count satisfies the minimum cell size threshold n_{c,t} >= tau, where tau = 3. Cells with fewer than 3 observations are marked as missing rather than imputed with arbitrary values.",
    )

    add_section_heading(doc, "3.3 System Architecture")
    add_p(
        doc,
        "The platform is engineered around a five-layer modular architecture, illustrated in Figure 3.1. Data flows sequentially from the top Data Collection and Ingestion Layer through the Persistence and Storage Layer, the 10-Step Data Preprocessing Layer, and the Analytical and Index Formulation Layer, culminating in the Flask Application and Presentation Layer.",
    )
    insert_figure(
        doc,
        "fig3_1_system_architecture.png",
        "3.1",
        "High-Level System Architecture Diagram of the Airfare Price Index Platform",
    )

    add_subsection_heading(doc, "3.3.1 Block 1: Data Collection and Ingestion Layer")
    add_p(
        doc,
        "Implemented in collectors/serpapi_collector.py, this layer queries the SerpApi Google Flights endpoint for all 25 route-by-window combinations. It enforces pre-run quota verification against the SerpApi Account API, exponential backoff retries, inter-request pacing delays, and API key redaction in all log files.",
    )

    add_subsection_heading(doc, "3.3.2 Block 2: Persistence and Atomic Storage Layer")
    add_p(
        doc,
        "Implemented in storage.py, this layer manages append-only raw observation storage (data/airfare_observations.csv), deterministic 16-character SHA-256 observation IDs, schema v1-to-v2 migration, and atomic file replacement via temporary files and os.replace() with retry handling for Windows file locks.",
    )

    add_subsection_heading(doc, "3.3.3 Block 3: Data Preprocessing and Provenance Layer")
    add_p(
        doc,
        "Implemented in analysis/clean_data.py and analysis/fill_missing_dates.py, this layer enforces 10 sequential validation and deduplication rules, diverts invalid or duplicate rows to data/rejected_observations.csv, and maintains strict separation between REAL_SERPAPI observations and SYNTHETIC_INTERPOLATED gap-filling estimates.",
    )

    add_subsection_heading(doc, "3.3.4 Block 4: Elementary Index and DGCA Weighting Layer")
    add_p(
        doc,
        "Implemented in analysis/calculate_index.py and analysis/backtest.py, this layer computes daily, weekly, and monthly cell medians, compiles the unweighted Jevons geometric index anchored to base period 2026-10-18 = 100.0, and integrates CY 2025 DGCA city-pair passenger shares to generate the traffic-weighted prototype series.",
    )

    add_subsection_heading(doc, "3.3.5 Block 5: Flask Dashboard and REST API Layer")
    add_p(
        doc,
        "Implemented in app.py with frontend templates in templates/index.html and static/dashboard.js, this layer serves the interactive web dashboard, JSON API endpoints, and seven UTF-8 BOM CSV download streams.",
    )

    add_section_heading(doc, "3.4 Data Collection")
    add_p(
        doc,
        "The system collects live advertised one-way economy fares for a single adult passenger in Indian Rupees (INR) from Google Flights accessed through SerpApi. Table 3.1 specifies the five monitored domestic trunk corridors and five advance-booking windows that define the 25-cell basket.",
    )
    add_table_caption(doc, "3.1", "Target Domestic Corridors and Advance-Booking Window Matrix Specifications")
    rt_headers = ["Route Code", "Origin Airport (IATA)", "Destination Airport (IATA)", "Advance Booking Windows", "Cells", "Corridor Significance"]
    rt_data = [
        ["DEL–BOM", "Delhi (DEL)", "Mumbai (BOM)", "T+1, T+7, T+15, T+30, T+45", "5", "Busiest Indian domestic trunk corridor linking national and financial capitals"],
        ["DEL–BLR", "Delhi (DEL)", "Bengaluru (BLR)", "T+1, T+7, T+15, T+30, T+45", "5", "Major north–south corporate and technology travel corridor"],
        ["BOM–BLR", "Mumbai (BOM)", "Bengaluru (BLR)", "T+1, T+7, T+15, T+30, T+45", "5", "High-frequency commercial corridor connecting financial and IT hubs"],
        ["DEL–CCU", "Delhi (DEL)", "Kolkata (CCU)", "T+1, T+7, T+15, T+30, T+45", "5", "Primary northern–eastern metropolitan trunk corridor"],
        ["BLR–HYD", "Bengaluru (BLR)", "Hyderabad (HYD)", "T+1, T+7, T+15, T+30, T+45", "5", "Short-haul southern technology corridor with competitive LCC service"],
    ]
    build_academic_table(doc, rt_headers, rt_data, col_widths=[0.85, 1.05, 1.15, 1.10, 0.45, 1.17])

    add_p(
        doc,
        "Figure 3.2 illustrates the automated data collection and quota-protected ingestion workflow. Scheduled daily at 12:00 IST via Windows Task Scheduler (or triggered manually from the CLI or dashboard), the collector first queries the SerpApi Account endpoint to verify that at least 25 monthly search credits remain. For each cell, it computes travel_date = collection_date + advance_days using the run's start date in IST so that runs crossing midnight maintain a consistent collection date. Both best_flights and other_flights groups returned by SerpApi are parsed, assigned deterministic SHA-256 observation IDs, and appended atomically to data/airfare_observations.csv.",
    )
    insert_figure(
        doc,
        "fig3_2_data_collection_flowchart.png",
        "3.2",
        "Automated Data Collection and Quota-Protected Ingestion Flowchart",
    )

    add_section_heading(doc, "3.5 Data Preprocessing")
    add_p(
        doc,
        "Raw web observations require systematic validation before entering index calculations. Figure 3.3 depicts the sequential 10-step data preprocessing and cleaning pipeline implemented in analysis/clean_data.py. Every row in data/airfare_observations.csv is evaluated against the following rules in strict order:",
    )
    add_p(
        doc,
        "Provenance Verification (invalid_provenance): Confirms that data_type, is_synthetic, and source labels are mutually consistent so synthetic estimates are never misclassified as live SerpApi observations.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "Critical Field Completeness (missing_critical_fields): Rejects any row missing collection_date, collection_time, airline, origin, destination, travel_date, advance_days, total_fare, currency, or source.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "ISO Date and Time Formatting (invalid_dates): Validates that collection_date and travel_date follow YYYY-MM-DD and collection_time follows HH:MM:SS.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Chronological Lead-Time Integrity (inconsistent_advance_days): Verifies that advance_days exactly equals (travel_date - collection_date) in calendar days.",
        bold_prefix="4. ",
    )
    add_p(
        doc,
        "Numeric Fare Parsing (non_numeric_fare): Strips currency symbols and thousand separators and verifies that total_fare parses to a finite floating-point number.",
        bold_prefix="5. ",
    )
    add_p(
        doc,
        "Strictly Positive Fare Check (nonpositive_fare): Rejects rows where total_fare <= 0.",
        bold_prefix="6. ",
    )
    add_p(
        doc,
        "Currency Whitelist Enforcement (unsupported_currency): Enforces currency == 'INR'; foreign-currency quotes are rejected without currency conversion.",
        bold_prefix="7. ",
    )
    add_p(
        doc,
        "IATA Airport Code & Basket Whitelist Validation (invalid_airport_code, route_not_configured, window_not_configured, departure_date_mismatch): Confirms 3-letter uppercase IATA codes, configured route membership, configured booking window membership, and departure date consistency.",
        bold_prefix="8. ",
    )
    add_p(
        doc,
        "Observation ID Uniqueness (duplicate_observation_id): Removes exact duplicate stored observation IDs if a collection file was re-imported.",
        bold_prefix="9. ",
    )
    add_p(
        doc,
        "Same-Day Snapshot Deduplication (same_day_snapshot_duplicate): When multiple collection runs occur on the same collection_date, identical flight observations (matching collection_date, route, travel_date, airline, flight_number, segment_flight_numbers, departure_time, arrival_time, stops, total_fare, currency, and data_type) are deduplicated by retaining only the earliest observation and archiving subsequent repeats in data/rejected_observations.csv.",
        bold_prefix="10. ",
    )
    insert_figure(
        doc,
        "fig3_3_preprocessing_flowchart.png",
        "3.3",
        "10-Step Data Preprocessing, Cleaning, and Audit Archive Flowchart",
    )

    add_section_heading(doc, "3.6 Data Storage and Management")
    add_p(
        doc,
        "The data persistence architecture combines transparent, version-controlled CSV/JSON tabular stores with relational schema integrity compatible with SQLite analytics. Figure 3.4 presents the Entity-Relationship (ER) schema linking the six core data entities: raw airfare observations, cleaned observations, rejected observations, cell representative fares, the airfare price index series, and official DGCA city-pair traffic records.",
    )
    insert_figure(
        doc,
        "fig3_4_database_er_diagram.png",
        "3.4",
        "Entity-Relationship and Relational Storage Schema Architecture",
    )
    add_p(
        doc,
        "To guarantee crash safety and prevent partial writes when files are inspected in external tools such as Microsoft Excel, storage.py writes every output dataset to a temporary file in the target folder, flushes OS file buffers via os.fsync(), and swaps the file into place using os.replace() with bounded retry logic. Table 3.2 defines the schema of the 30-column version-2 observation record.",
    )
    add_table_caption(doc, "3.2", "Data Dictionary and Storage Field Specifications")
    dd_headers = ["Field Name", "Data Type", "Constraint", "Description and Validation Standard"]
    dd_data = [
        ["observation_id", "String (16)", "PRIMARY KEY", "Deterministic SHA-256 hex digest of core flight observation attributes"],
        ["run_id", "String (15)", "NOT NULL", "Collection run identifier formatted as YYYYMMDDTHHMMSS in IST"],
        ["collection_date", "Date (ISO)", "NOT NULL", "IST calendar date when the collection run started (YYYY-MM-DD)"],
        ["collection_time", "Time (ISO)", "NOT NULL", "IST timestamp when the search query completed (HH:MM:SS)"],
        ["airline", "String (64)", "NOT NULL", "Marketing/operating airline name (e.g., IndiGo, Air India, Akasa Air)"],
        ["origin / destination", "String (3)", "IATA CODE", "3-letter uppercase IATA origin and destination airport codes"],
        ["route", "String (7)", "WHITELIST", "Canonical route code (DEL-BOM, DEL-BLR, BOM-BLR, DEL-CCU, BLR-HYD)"],
        ["travel_date", "Date (ISO)", "NOT NULL", "Scheduled departure date of the flight (YYYY-MM-DD)"],
        ["advance_days", "Integer", "IN {1,7,15,30,45}", "Advance booking lead time in days (travel_date - collection_date)"],
        ["booking_window", "String (4)", "NOT NULL", "Standardized window label (T+1, T+7, T+15, T+30, T+45)"],
        ["flight_number", "String (32)", "NULLABLE", "Primary flight number (e.g., 6E 356, AI 2678, IX 1250)"],
        ["departure_time / arrival_time", "String (16)", "NULLABLE", "Scheduled local departure and arrival timestamps"],
        ["duration_minutes / stops", "Integer", "NULLABLE", "Total itinerary duration in minutes and number of intermediate stops"],
        ["total_fare", "Float", "CHECK (> 0)", "Advertised one-way economy total fare for 1 adult in INR"],
        ["currency", "String (3)", "CHECK ('INR')", "ISO 4217 currency code; strictly enforced as INR"],
        ["source", "String (64)", "NOT NULL", "Provenance source label (SerpApi Google Flights vs Synthetic label)"],
        ["data_type / is_synthetic", "String / Bool", "PROVENANCE", "REAL_SERPAPI (False) or SYNTHETIC_INTERPOLATED (True)"],
    ]
    build_academic_table(doc, dd_headers, dd_data, col_widths=[1.25, 0.85, 0.95, 2.72])

    add_section_heading(doc, "3.7 Data Analysis")
    add_p(
        doc,
        "The analytical module (analysis/analyze_data.py) processes the cleaned real observation dataset (data/cleaned_airfare_observations.csv) to generate four structured analytical views saved in data/analysis_summary.json and reports/*.md: (1) Route-level descriptive statistics (observation count, median, mean, minimum, maximum, standard deviation, and active collection dates across the 5 routes); (2) Advance-booking window curves (fare distributions across T+1, T+7, T+15, T+30, and T+45); (3) Airline market share and pricing dispersion (identifying carriers with >= 10 observations as statistically comparable across routes); and (4) Flight-level repeated price changes (matching identical route, flight_number, and travel_date across consecutive collection dates to measure exact ticket price adjustments as departure approaches).",
    )

    add_section_heading(doc, "3.8 Airfare Price Index Calculation")
    add_p(
        doc,
        "The Airfare Price Index measures the percentage change in the representative price level of the domestic flight basket in period t relative to a designated base period 0. For an individual cell or elementary series, the price relative is scaled to a base index of 100.0 as expressed in Equation (3.3):",
    )
    add_equation(
        doc,
        "Airfare Price Index (I_t) = ( Current Representative Fare (P_t) / Base Representative Fare (P_0) ) x 100",
        "3.3",
    )
    add_p(
        doc,
        "Illustrative Calculation: If the representative fare for a route-window cell in the base period is P_0 = ₹4,000 and the representative fare in the current period rises to P_t = ₹5,000, the cell price index is obtained via Equation (3.4):",
    )
    add_equation(doc, "I_t = ( 5000 / 4000 ) x 100 = 125.00", "3.4")
    add_p(
        doc,
        "indicating a +25.00% increase relative to the base period. To aggregate across the K matched basket cells c in {1, ..., K} in period t, the platform implements the unweighted Jevons geometric mean formula recommended by the ILO/IMF CPI Manual [1], [13], as defined in Equation (3.5):",
    )
    add_equation(
        doc,
        "I_t^{Jevons} = 100 x exp( (1 / K) * sum_{c=1}^{K} ln( P_{c,t} / P_{c,0} ) ) = 100 x ( prod_{c=1}^{K} P_{c,t} )^{1/K} / ( prod_{c=1}^{K} P_{c,0} )^{1/K}",
        "3.5",
    )
    add_p(
        doc,
        "where P_{c,t} is the cell median fare in period t (for daily series, the daily cell median; for ISO weekly series, the median of daily cell medians within the Monday–Sunday week; for monthly series, the median of daily cell medians within the calendar month) and P_{c,0} is the corresponding cell median in the base period.",
    )
    add_p(
        doc,
        "Base Period Selection and Coverage Thresholds: The daily base period is anchored to 2026-10-18 = 100.0 (weekly base: 2026-W42 = 100.0; monthly base: 2026-10 = 100.0), which is the earliest collection date achieving complete 100% basket coverage across all 25 route-by-window cells (including the T+45 horizon). A period is published with status 'ok' when coverage C_t = K/25 = 1.00 (25/25 cells), with status 'partial_coverage' when 0.75 <= C_t < 1.00 (19 to 24 cells, such as the 20/25 coverage on early collection dates prior to 18 October 2026), and suppressed with status 'insufficient_data' if C_t < 0.75.",
    )
    add_p(
        doc,
        "Official DGCA Route Traffic Weighting: To evaluate how passenger volume concentration affects the aggregate index, the module analysis/backtest.py ingests 12 months (January to December 2025) of official city-pair scheduled domestic passenger traffic published by the DGCA [5]. Across the five monitored corridors, a total of 10,168,752 scheduled passengers were transported in Calendar Year 2025. The fixed basket weight w_r for route r is calculated as shown in Equation (3.6):",
    )
    add_equation(
        doc,
        "w_r = Passengers_{r,2025} / sum_{j=1}^{5} Passengers_{j,2025} ,   where sum_{r=1}^{5} w_r = 1.0",
        "3.6",
    )
    add_p(
        doc,
        "Using these official passenger shares (DEL–BOM: 32.21%, DEL–BLR: 22.71%, BOM–BLR: 19.54%, DEL–CCU: 13.74%, and BLR–HYD: 11.80%), the traffic-weighted prototype index I_t^{weighted} is computed as a weighted aggregate of the route-level indices RouteIndex_{r,t}, as expressed in Equation (3.7):",
    )
    add_equation(doc, "I_t^{weighted} = sum_{r=1}^{5} w_r x RouteIndex_{r,t}", "3.7")
    add_p(
        doc,
        "Figure 3.5 illustrates the complete index calculation and DGCA passenger traffic weighting workflow.",
    )
    insert_figure(
        doc,
        "fig3_5_index_calculation_workflow.png",
        "3.5",
        "Elementary Index Calculation and Passenger Weighting Workflow",
    )

    add_section_heading(doc, "3.9 Hardware and Software Requirements")
    add_p(
        doc,
        "The hardware and software specifications utilized to develop, test, and operate the Airfare Price Index platform are documented in Table 3.3 and Table 3.4, respectively. Table 3.5 outlines the architectural role of each technology component.",
    )
    add_table_caption(doc, "3.3", "Hardware Requirements Specification")
    hw_headers = ["Hardware Component", "Minimum Specification", "Development / Execution Environment"]
    hw_data = [
        ["Processor (CPU)", "Dual-Core 64-bit Processor @ 2.0 GHz", "Intel Core i5 / AMD Ryzen 5 (4+ Cores, 2.40 GHz+)"],
        ["System Memory (RAM)", "4 GB DDR4 RAM", "8 GB DDR4 SDRAM @ 3200 MHz"],
        ["Disk Storage", "1 GB free disk space", "512 GB NVMe M.2 Solid State Drive (SSD)"],
        ["Network Connectivity", "Broadband internet (for SerpApi requests)", "High-speed Wi-Fi / Ethernet LAN (100 Mbps)"],
        ["Display Resolution", "1366 x 768 pixels (WXGA)", "1920 x 1080 pixels (Full HD 1080p)"],
    ]
    build_academic_table(doc, hw_headers, hw_data, col_widths=[1.45, 2.05, 2.27])

    add_table_caption(doc, "3.4", "Software Requirements and Framework Specifications")
    sw_headers = ["Software Component", "Version / Release", "Functional Role in Project"]
    sw_data = [
        ["Operating System", "Microsoft Windows 11 (64-bit)", "Host OS, PowerShell execution, and Windows Task Scheduler"],
        ["Programming Language", "Python 3.13 (64-bit)", "Core implementation language across all pipeline modules"],
        ["Data Processing Libraries", "Pandas 3.0 & NumPy 2.5", "Vectorized tabular cleaning, median aggregation, and Jevons math"],
        ["Web Application Framework", "Flask 3.1", "Backend web server, HTML template rendering, and JSON/CSV REST APIs"],
        ["HTTP Client & Config", "Requests & python-dotenv", "SerpApi REST communication with backoff retries and .env loading"],
        ["Data Ingestion Source", "SerpApi Google Flights API", "Authorized structured JSON retrieval of advertised Google Flights fares"],
        ["Frontend Visualization", "HTML5, CSS3, JS & Chart.js", "Interactive dashboard charts, filter controls, and responsive tables"],
        ["Testing Framework", "Python unittest (Standard Lib)", "Offline unit test suite (95 tests) using saved JSON fixtures"],
    ]
    build_academic_table(doc, sw_headers, sw_data, col_widths=[1.45, 1.45, 2.87])

    add_table_caption(doc, "3.5", "Technology Stack Components and Architectural Roles")
    ts_headers = ["Layer", "Technology", "Architectural Justification"]
    ts_data = [
        ["Ingestion Layer", "SerpApi + Requests", "Provides reliable Google Flights JSON payloads without brittle HTML scraping or IP bans"],
        ["Storage Layer", "CSV / JSON + SQLite Compatible", "Append-only human-readable logs with atomic os.replace() commits and SHA-256 IDs"],
        ["Cleaning & Index Layer", "Python + Pandas + NumPy", "Deterministic 10-step filtering, grouped cell medians, and logarithmic Jevons aggregation"],
        ["Presentation Layer", "Flask + Chart.js + Vanilla JS", "Zero-build-step interactive dashboard with multi-series toggles and UTF-8 BOM CSV exports"],
        ["Automation & QA Layer", "Task Scheduler + unittest", "Unattended daily 12:00 IST execution and 100% offline test verification without API quota usage"],
    ]
    build_academic_table(doc, ts_headers, ts_data, col_widths=[1.25, 1.45, 3.07])

    add_section_heading(doc, "3.10 Flowchart and Algorithm")
    add_p(
        doc,
        "Figure 3.6 illustrates the end-to-end interaction workflow between the client web browser, the Flask application server, and the underlying analytical data stores. Table 3.6 summarizes the ordered execution stages managed by update_project.py and their primary output files.",
    )
    insert_figure(
        doc,
        "fig3_6_dashboard_workflow.png",
        "3.6",
        "Flask Dashboard Application Workflow and Visualization Pipeline",
    )

    add_table_caption(doc, "3.6", "Automated Pipeline Execution Stages and Output Artifacts")
    ps_headers = ["Stage", "Module Path", "Primary Output Artifacts", "Stage Responsibility"]
    ps_data = [
        ["1. Collect", "collectors/serpapi_collector.py", "data/airfare_observations.csv, collection_log.csv, collection_status.json", "Queries 25 route x window cells via SerpApi and appends raw rows"],
        ["2. Fill Gaps", "analysis/fill_missing_dates.py", "reports/data_gap_report.csv (+ labelled synthetic rows)", "Linearly interpolates uncollected calendar dates for reference series"],
        ["3. Clean", "analysis/clean_data.py", "data/cleaned_airfare_observations.csv, rejected_observations.csv, cleaning_report.json", "Applies 10 validation & deduplication rules and writes audit report"],
        ["4. Analyse", "analysis/analyze_data.py", "data/analysis_summary.json, price_changes.csv, reports/*.md", "Computes route, window, airline, and same-flight price change stats"],
        ["5. Index", "analysis/calculate_index.py", "data/daily_*, weekly_*, monthly_airfare_price_index.csv, index_metadata.json", "Calculates cell medians and Jevons index series (Base 2026-10-18=100)"],
        ["6. Weighting", "analysis/backtest.py", "data/weighted_prototype_index.csv, backtest_report.json", "Applies CY 2025 DGCA passenger shares and computes tracking metrics"],
        ["7. Dashboard", "app.py", "Web UI (http://127.0.0.1:5000) & /api/* JSON/CSV routes", "Serves interactive visualizations, filterable tables, and CSV downloads"],
    ]
    build_academic_table(doc, ps_headers, ps_data, col_widths=[0.85, 1.45, 1.75, 1.72])

    add_p(
        doc,
        "The core algorithmic procedures for quota-protected ingestion, 10-step cleaning with same-day snapshot deduplication, and Jevons index compilation are presented in Algorithms 3.1, 3.2, and 3.3:",
    )

    add_code_block(
        doc,
        """Algorithm 3.1: Quota-Protected SerpApi Airfare Collection (collectors/serpapi_collector.py)
Input: Routes R (5 pairs), Booking Windows W = [1, 7, 15, 30, 45], API Key K_api
Output: Appended rows in data/airfare_observations.csv, run summary in collection_status.json
1: collection_date <- CurrentDateIST(); run_id <- FormatRunID(collection_date, CurrentTimeIST())
2: remaining_credits <- QuerySerpApiAccountQuota(K_api)
3: IF remaining_credits < |R| * |W| THEN
4:     WriteStatus('aborted_insufficient_quota'); RETURN ExitCode(1)
5: END IF
6: FOR EACH route (origin, dest) IN R DO
7:     FOR EACH window_days w IN W DO
8:         travel_date <- collection_date + w days
9:         response_json <- QueryGoogleFlightsWithRetry(origin, dest, travel_date, currency='INR')
10:        FOR EACH flight_item IN ExtractBestAndOtherFlights(response_json) DO
11:            obs_id <- SHA256_16(collection_date, origin, dest, travel_date, flight_item)
12:            row <- BuildSchemaV2Row(obs_id, run_id, flight_item, data_type='REAL_SERPAPI')
13:            buffer.append(row)
14:        END FOR
15:        Sleep(DELAY_BETWEEN_REQUESTS_SECONDS)
16:    END FOR
17: END FOR
18: AtomicAppendCSV('data/airfare_observations.csv', buffer)
19: RETURN ExitCode(0)""",
    )

    add_code_block(
        doc,
        """Algorithm 3.2: 10-Step Data Cleaning and Same-Day Snapshot Deduplication (analysis/clean_data.py)
Input: Raw observations table D_raw (16,584 rows)
Output: Cleaned dataset D_clean (12,400 rows), Rejected log D_rej (4,184 rows)
1: Initialize D_clean <- EmptyList, D_rej <- EmptyList, seen_snapshots <- EmptySet
2: Sort D_raw chronologically by (collection_date, collection_time, observation_id)
3: FOR EACH row r IN D_raw DO
4:     IF NOT ValidProvenance(r) THEN D_rej.append(r, 'invalid_provenance'); CONTINUE
5:     IF MissingCriticalFields(r) THEN D_rej.append(r, 'missing_critical_fields'); CONTINUE
6:     IF NOT ValidISODates(r) OR (r.travel_date - r.collection_date != r.advance_days) THEN
7:         D_rej.append(r, 'invalid_dates_or_advance_days'); CONTINUE
8:     END IF
9:     IF NOT IsPositiveNumber(r.total_fare) OR r.currency != 'INR' THEN
10:        D_rej.append(r, 'invalid_fare_or_currency'); CONTINUE
11:    END IF
12:    IF r.route NOT IN ConfigRoutes OR r.advance_days NOT IN ConfigWindows THEN
13:        D_rej.append(r, 'unconfigured_cell'); CONTINUE
14:    END IF
15:    snap_key <- (r.collection_date, r.route, r.travel_date, r.airline, r.flight_number,
                    r.departure_time, r.arrival_time, r.stops, r.total_fare, r.currency, r.data_type)
16:    IF snap_key IN seen_snapshots THEN
17:        D_rej.append(r, 'same_day_snapshot_duplicate'); CONTINUE
18:    END IF
19:    seen_snapshots.add(snap_key); D_clean.append(r)
20: END FOR
21: AtomicWriteCSV('data/cleaned_airfare_observations.csv', D_clean)
22: AtomicWriteCSV('data/rejected_observations.csv', D_rej)""",
    )

    add_code_block(
        doc,
        """Algorithm 3.3: Elementary Jevons Price Index & DGCA Weighting (analysis/calculate_index.py)
Input: Cleaned real observations D_real (11,725 rows), Base period T_0 = '2026-10-18', DGCA weights w_r
Output: Daily, Weekly, Monthly Index CSVs and Weighted Prototype Index CSV
1: FOR EACH period t AND basket cell c = (route r, window w) DO
2:     fares <- D_real.filter(period=t, route=r, window=w).total_fare
3:     IF count(fares) >= 3 THEN P_{c,t} <- Median(fares) ELSE P_{c,t} <- MISSING
4: END FOR
5: BaseMedians <- { c : P_{c,T_0} for all c in BasketCells }   // 25/25 cells present on 2026-10-18
6: FOR EACH period t DO
7:     Matched <- { c in BasketCells : P_{c,t} != MISSING and P_{c,T_0} != MISSING }
8:     coverage <- |Matched| / 25.0
9:     IF coverage >= 0.75 THEN
10:        I_t^{Jevons} <- 100.0 * exp( (1 / |Matched|) * sum_{c in Matched} ln(P_{c,t} / P_{c,T_0}) )
11:        status <- 'ok' IF coverage == 1.0 ELSE 'partial_coverage'
12:        I_t^{weighted} <- sum_{r in Routes} ( w_r * RouteJevonsIndex(r, t) )
13:    ELSE
14:        I_t^{Jevons} <- NULL; status <- 'insufficient_data'
15:    END IF
16: END FOR""",
    )

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER IV – RESULTS AND DISCUSSION
    # -----------------------------------------------------------------------
    print("Writing Chapter IV – Results and Discussion...")
    add_chapter_title(doc, "CHAPTER IV – RESULTS AND DISCUSSION")

    add_section_heading(doc, "4.1 Dataset Analysis")
    add_p(
        doc,
        "The empirical evaluation of the Airfare Price Index platform is based on the complete dataset accumulated through 1 November 2026 (cleaning report generated on 2026-11-01 21:42:24, Methodology Version 2.0). Across 16 active collection dates between 27 September 2026 and 1 November 2026, a total of 16,584 raw observation rows were stored in data/airfare_observations.csv, consisting of 15,909 raw live SerpApi Google Flights records and 675 synthetic gap-filling reference estimates across 27 uncollected dates.",
    )
    add_p(
        doc,
        "Applying the 10-step data quality and deduplication pipeline produced a 100% reconciled audit trail, detailed in Table 4.1. Out of 16,584 raw rows, 65 legacy test rows were removed due to missing critical fields (leaving 16,519 rows), and 4,119 rows were isolated as same-day snapshot duplicates caused by repeated collection runs on the same calendar day returning cached flight fares. All 4,184 removed rows (25.23%) were archived with timestamps and rejection reasons in data/rejected_observations.csv. The remaining 12,400 valid cleaned rows (74.77%)—comprising 11,725 real SerpApi observations and 675 synthetic reference estimates—were written to data/cleaned_airfare_observations.csv. Note that earlier interim runs prior to the 26 October and 1 November 2026 collections held 15,165 raw and 10,981 cleaned rows (and the initial 18 October snapshot held 8,678 raw and 4,494 cleaned rows); all tables and analyses in this final report reflect the latest authoritative 16,584-row dataset.",
    )

    add_table_caption(doc, "4.1", "Dataset Ingestion, 10-Step Cleaning Audit, and Reconciliation Summary")
    dq_headers = ["Dataset Stage / Validation Rule", "Removed", "Rows Remaining", "Share of Raw (%)", "Audit Disposition & Provenance Note"]
    dq_data = [
        ["Total Raw Observations Ingested", "—", "16,584", "100.00%", "Stored in data/airfare_observations.csv (15,909 real + 675 synthetic)"],
        ["Step 1: invalid_provenance", "0", "16,584", "100.00%", "All rows passed real vs. synthetic provenance check"],
        ["Step 2: missing_critical_fields", "65", "16,519", "99.61%", "65 incomplete legacy rows diverted to rejected_observations.csv"],
        ["Steps 3–9: Dates, Fare, INR, IATA, Basket, ID", "0", "16,519", "99.61%", "Zero violations across ISO dates, INR currency, and route/window rules"],
        ["Step 10: same_day_snapshot_duplicate", "4,119", "12,400", "74.77%", "4,119 same-day repeated observations isolated in rejected_observations.csv"],
        ["Total Rejected Observations Archived", "4,184", "—", "25.23%", "65 invalid + 4,119 duplicates preserved for forensic auditability"],
        ["Final Cleaned Dataset (All Series)", "—", "12,400", "74.77%", "Saved in data/cleaned_airfare_observations.csv"],
        ["  • Cleaned Real SerpApi Observations", "—", "11,725", "70.70%", "Used for primary Real-Only Index across 16 collection dates"],
        ["  • Synthetic Reference Estimates", "—", "675", "4.07%", "Used exclusively in separate 43-period Reference Series (27 gap dates)"],
    ]
    build_academic_table(doc, dq_headers, dq_data, col_widths=[1.55, 0.65, 0.85, 0.80, 1.92])

    add_p(
        doc,
        "Table 4.2 presents the cell-level collection coverage matrix showing how the 11,725 cleaned real SerpApi observations are distributed across the 5 routes and 5 advance-booking windows (25 basket cells). Every single cell contains between 141 and 852 verified real observations—far exceeding the minimum cell threshold of 3 observations.",
    )

    add_table_caption(doc, "4.2", "Cleaned Real Observation Coverage Across the 25 Route-by-Booking-Window Basket Cells")
    cov_headers = ["Route Corridor", "T+1 (1 Day)", "T+7 (7 Days)", "T+15 (15 Days)", "T+30 (30 Days)", "T+45 (45 Days)", "Total Real Obs.", "Share (%)"]
    cov_data = [
        ["DEL → BOM", "787", "755", "784", "852", "492", "3,670", "31.30%"],
        ["DEL → BLR", "602", "575", "548", "611", "326", "2,662", "22.70%"],
        ["BOM → BLR", "489", "492", "506", "575", "322", "2,384", "20.33%"],
        ["DEL → CCU", "408", "384", "340", "319", "173", "1,624", "13.85%"],
        ["BLR → HYD", "357", "327", "291", "269", "141", "1,385", "11.81%"],
        ["Total Across Basket", "2,643", "2,533", "2,469", "2,626", "1,454", "11,725", "100.00%"],
    ]
    build_academic_table(doc, cov_headers, cov_data, col_widths=[1.05, 0.65, 0.65, 0.70, 0.70, 0.70, 0.72, 0.60])

    add_p(
        doc,
        "Figure 4.1 displays the actual implemented 'Data quality and coverage' section of the project dashboard, confirming the 16,584 raw rows, 12,400 cleaned rows (in the Real + synthetic reference view), 4,119 duplicates removed, 65 invalid rows removed, the 10-step cleaning audit breakdown, the 25-cell coverage grid, and the timestamped collection run log.",
    )
    insert_figure(
        doc,
        "ss_data_quality_coverage.png",
        "4.1",
        "Dashboard Data Quality, 10-Step Cleaning Audit Trail, and 25-Cell Collection Coverage Matrix",
    )

    add_section_heading(doc, "4.2 Implementation Details")
    add_p(
        doc,
        "The project is implemented as a modular Python 3.13 / Flask 3.1 software package organized into clean functional directories: config.py defines the 5 routes, 5 booking windows, IST timezone helpers, SerpApi parameters, and file paths; storage.py provides atomic CSV/JSON file writes and schema v2 migration; collectors/serpapi_collector.py executes quota-checked Google Flights queries; analysis/fill_missing_dates.py generates labelled reference interpolations; analysis/clean_data.py enforces the 10-step cleaning rules; analysis/analyze_data.py computes route, window, airline, and price-change tables; analysis/calculate_index.py computes the Jevons index across daily, weekly, and monthly frequencies; analysis/backtest.py computes the DGCA traffic-weighted prototype series; update_project.py orchestrates the entire pipeline under a file lock (.pipeline.lock); and app.py serves the web dashboard and REST endpoints.",
    )

    add_subsection_heading(doc, "4.2.1 Metric 1: Basket Cell Coverage Ratio (C_t)")
    add_p(
        doc,
        "The statistical reliability of each index period t is evaluated using the Basket Coverage Ratio C_t, defined in Equation (4.1) as the proportion of the 25 target route-by-window cells containing at least 3 valid real observations:",
    )
    add_equation(doc, "C_t = ( 1 / 25 ) * sum_{c=1}^{25} I( n_{c,t} >= 3 )", "4.1")
    add_p(
        doc,
        "From 18 October 2026 through 1 November 2026 (9 collection dates), the system achieved C_t = 25/25 = 1.00 (100% coverage, status 'ok'). On the 7 earlier collection dates (27 September to 17 October 2026, before the T+45 window was added), the system achieved C_t = 20/25 = 0.80 (80% coverage, status 'partial_coverage'), satisfying the >= 75% publication threshold.",
    )

    add_subsection_heading(doc, "4.2.2 Metric 2: Pearson Correlation (r) and Mean Absolute Divergence (MAD)")
    add_p(
        doc,
        "To quantify the sensitivity of the index to route passenger weights, the unweighted baseline I_t and the DGCA traffic-weighted prototype I_t^w are compared across all N = 16 real collection dates using the Pearson correlation coefficient r in Equation (4.2) and the Mean Absolute Divergence (MAD) in Equation (4.3):",
    )
    add_equation(
        doc,
        "r = sum_{t=1}^{N} (I_t - mean(I)) (I_t^w - mean(I^w)) / sqrt( sum (I_t - mean(I))^2 * sum (I_t^w - mean(I^w))^2 ) = 0.938",
        "4.2",
    )
    add_equation(
        doc,
        "MAD = ( 1 / N ) * sum_{t=1}^{N} | I_t - I_t^w | = 2.60 index points   (Max Difference = 6.13 points)",
        "4.3",
    )
    add_p(
        doc,
        "The strong correlation of r = 0.938 and modest Mean Absolute Divergence of 2.60 index points across all 16 real collection dates (2.71 points in the earlier 14-date interim run) confirm that the unweighted Jevons baseline closely tracks the passenger-weighted trajectory while the weighted prototype tempers volatility on smaller corridors.",
    )

    add_section_heading(doc, "4.3 Dashboard Design and Implementation")
    add_p(
        doc,
        "The user interface is implemented as a responsive Flask web application (templates/index.html, static/style.css, and static/dashboard.js). As shown in Figure 4.2, the top navigation bar displays the project title ('AIRFARE PRICE INDEX · India domestic routes · Academic Prototype'), the timestamp of the newest stored fares (2026-11-01 21:40:13), a live 'STORED DATA LOADED' status badge, an interactive 'Collect latest fares' trigger button, a refresh button, and a dark/light mode toggle.",
    )
    add_p(
        doc,
        "Directly beneath the header, a multi-parameter filter bar enables users to filter the entire dashboard by Index frequency (Daily, Weekly, Monthly), Route (All routes or any of the 5 corridors), Booking window (All windows or T+1 to T+45), Airline (All airlines or specific carriers), Data series ('Real data only (unweighted)', 'Real + synthetic reference', or 'DGCA traffic-weighted prototype'), and custom From/To date ranges with a one-click Reset button. An informational banner notes that data is collected automatically every day at 12:00 IST from Google Flights via SerpApi. Below the banner, eight Executive Summary KPI Cards present real-time metrics: Latest prototype index (100.85 on 2026-11-01, +0.85% vs base), Base index (100 on base period 2026-10-18), Latest representative fare (₹8,562, geometric mean of cell medians), Base representative fare (₹8,489), Raw observations (16,584), Cleaned observations (11,725 real rows across 16 collection dates), Routes (5 across T+1 to T+45), and Latest collection status (success, 902 new fares saved on 2026-11-01 21:40:13).",
    )
    insert_figure(
        doc,
        "ss_dashboard_header_kpis.png",
        "4.2",
        "Main Dashboard Header, Multi-Parameter Filter Controls, and Executive Summary KPI Cards",
    )

    add_section_heading(doc, "4.4 Airfare Price Index Results")
    add_p(
        doc,
        "Table 4.3 presents the complete daily Airfare Price Index series across all 16 real collection dates from 27 September 2026 to 1 November 2026, comparing the unweighted Jevons baseline against the DGCA CY 2025 traffic-weighted prototype index. Both series capture the pronounced pre-Diwali festive airfare surge peaking on 16 October 2026 (unweighted index 111.85, representative fare ₹9,594.46; DGCA-weighted index 110.98), followed by normalization to the base period on 18 October 2026 (100.00, base representative fare ₹8,489.20), a post-festival dip to 96.68 on 20 October 2026, a weekend rebound to 104.04 on 24 October 2026, and a latest reading of 100.85 (+0.85% vs base, representative fare ₹8,561.53) on 1 November 2026.",
    )

    add_table_caption(doc, "4.3", "Empirical Daily Airfare Price Index Trajectory (Unweighted Baseline vs. DGCA Traffic-Weighted Prototype)")
    di_headers = ["Collection Date", "Rep. Fare (INR)", "Base Fare (INR)", "Unweighted Index", "Change vs Base", "DGCA Weighted Index", "Abs. Diff (pts)", "Real Obs.", "Cells", "Status"]
    di_data = [
        ["2026-09-27", "₹8,905.36", "₹8,578.00", "103.82", "+3.82%", "101.46", "2.36", "707", "20/25", "partial_coverage"],
        ["2026-10-04", "₹9,107.52", "₹8,578.00", "106.17", "+6.17%", "101.33", "4.84", "707", "20/25", "partial_coverage"],
        ["2026-10-05", "₹8,358.23", "₹8,578.00", "97.44", "-2.56%", "92.76", "4.68", "699", "20/25", "partial_coverage"],
        ["2026-10-06", "₹8,843.38", "₹8,578.00", "103.09", "+3.09%", "96.96", "6.13", "706", "20/25", "partial_coverage"],
        ["2026-10-10", "₹9,303.69", "₹8,578.00", "108.46", "+8.46%", "104.91", "3.55", "399", "20/25", "partial_coverage"],
        ["2026-10-16", "₹9,594.46", "₹8,578.00", "111.85", "+11.85%", "110.98", "0.87", "415", "20/25", "partial_coverage"],
        ["2026-10-17", "₹9,189.93", "₹8,578.00", "107.13", "+7.13%", "106.14", "0.99", "408", "20/25", "partial_coverage"],
        ["2026-10-18 (Base)", "₹8,489.20", "₹8,489.20", "100.00", "0.00%", "100.00", "0.00", "687", "25/25", "ok"],
        ["2026-10-19", "₹8,222.54", "₹8,489.20", "96.86", "-3.14%", "95.68", "1.18", "562", "25/25", "ok"],
        ["2026-10-20", "₹8,207.35", "₹8,489.20", "96.68", "-3.32%", "94.84", "1.84", "524", "25/25", "ok"],
        ["2026-10-21", "₹8,279.43", "₹8,489.20", "97.53", "-2.47%", "95.06", "2.47", "666", "25/25", "ok"],
        ["2026-10-23", "₹8,827.86", "₹8,489.20", "103.99", "+3.99%", "100.17", "3.82", "894", "25/25", "ok"],
        ["2026-10-24", "₹8,832.03", "₹8,489.20", "104.04", "+4.04%", "100.78", "3.26", "896", "25/25", "ok"],
        ["2026-10-25", "₹8,733.81", "₹8,489.20", "102.88", "+2.88%", "100.62", "2.26", "1,229", "25/25", "ok"],
        ["2026-10-26", "₹8,221.34", "₹8,489.20", "96.84", "-3.16%", "94.52", "2.32", "1,324", "25/25", "ok"],
        ["2026-11-01", "₹8,561.53", "₹8,489.20", "100.85", "+0.85%", "99.79", "1.06", "902", "25/25", "ok"],
    ]
    build_academic_table(doc, di_headers, di_data, col_widths=[0.72, 0.62, 0.62, 0.56, 0.55, 0.58, 0.50, 0.46, 0.44, 0.72])

    add_p(
        doc,
        "Table 4.4 summarizes the aggregated ISO weekly index series (6 real weekly periods, base 2026-W42 = 100.0) and calendar monthly index series (3 real monthly periods, base 2026-10 = 100.0).",
    )
    add_table_caption(doc, "4.4", "Weekly and Monthly Aggregated Airfare Price Index Series")
    wm_headers = ["Frequency", "Period", "Date Range", "Rep. Fare (INR)", "Base Fare (INR)", "Price Index", "Change vs Base", "Real Obs.", "Days", "Cells", "Status"]
    wm_data = [
        ["Weekly", "2026-W39", "2026-09-21 to 09-27", "₹8,905.36", "₹9,123.70", "97.61", "-2.39%", "707", "1", "20/25", "partial_coverage"],
        ["Weekly", "2026-W40", "2026-09-28 to 10-04", "₹9,107.52", "₹9,123.70", "99.82", "-0.18%", "707", "1", "20/25", "partial_coverage"],
        ["Weekly", "2026-W41", "2026-10-05 to 10-11", "₹8,523.06", "₹9,123.70", "93.42", "-6.58%", "1,804", "3", "20/25", "partial_coverage"],
        ["Weekly", "2026-W42 (Base)", "2026-10-12 to 10-18", "₹8,918.55", "₹8,918.55", "100.00", "0.00%", "1,510", "3", "25/25", "ok"],
        ["Weekly", "2026-W43", "2026-10-19 to 10-25", "₹8,391.54", "₹8,918.55", "94.09", "-5.91%", "4,771", "6", "25/25", "ok"],
        ["Weekly", "2026-W44", "2026-10-26 to 11-01", "₹8,415.59", "₹8,918.55", "94.36", "-5.64%", "2,226", "2", "25/25", "ok"],
        ["Monthly", "2026-09", "2026-09-01 to 09-30", "₹8,905.36", "₹8,371.65", "106.38", "+6.38%", "707", "1", "20/25", "partial_coverage"],
        ["Monthly", "2026-10 (Base)", "2026-10-01 to 10-31", "₹8,304.02", "₹8,304.02", "100.00", "0.00%", "10,116", "14", "25/25", "ok"],
        ["Monthly", "2026-11", "2026-11-01 to 11-30", "₹8,561.53", "₹8,304.02", "103.10", "+3.10%", "902", "1", "25/25", "ok"],
    ]
    build_academic_table(doc, wm_headers, wm_data, col_widths=[0.52, 0.65, 0.88, 0.60, 0.60, 0.50, 0.52, 0.45, 0.32, 0.38, 0.35])

    add_p(
        doc,
        "Figure 4.3 plots the comparative trajectory of the unweighted Jevons baseline index and the DGCA traffic-weighted prototype index across the 16 real collection dates, while Figure 4.4 shows the actual dashboard screenshot of the 'Index trend' panel in the 'Real + synthetic reference series' view. As visible in Figure 4.4, the dashboard clearly warns the user that synthetic values (675 estimates across 27 dates, plotted as a dashed orange line with hollow triangles and pre-collection diamonds) are estimates used only to bridge missing dates and are never mixed into the real SerpApi observation series (plotted as a solid blue line).",
    )
    insert_figure(
        doc,
        "fig4_1_index_trends.png",
        "4.3",
        "Prototype Airfare Price Index Trend Comparison Across 16 Real Collection Dates",
    )
    insert_figure(
        doc,
        "ss_index_trend_reference.jpg",
        "4.4",
        "Dashboard Interactive Index Trend Visualization Comparing Real SerpApi Observations and Synthetic Reference Series",
    )

    add_p(
        doc,
        "Table 4.5 details the official Calendar Year 2025 DGCA scheduled domestic passenger volumes across the five monitored trunk corridors (totalling 10,168,752 passengers) and their resulting basket weights. Figure 4.5 presents the actual dashboard screenshot of the 'DGCA Official Aviation Context & Route Weighting' panel, showing the four KPI cards (1,01,68,752 monitored passengers, 5 target city pairs, r = 0.938 index correlation, and 2.60 pts mean absolute divergence), the route weight distribution table, and the interactive route traffic share donut chart.",
    )
    add_table_caption(doc, "4.5", "Official CY 2025 DGCA Scheduled Domestic Passenger Traffic and Basket Weights")
    dg_headers = ["Route Code", "City Pair Corridor", "Months Covered", "CY 2025 Scheduled Passengers", "Basket Weight Share (%)"]
    dg_data = [
        ["DEL–BOM", "Delhi ⇄ Mumbai", "12 (Jan–Dec 2025)", "3,275,526 (32,75,526)", "32.21%"],
        ["DEL–BLR", "Delhi ⇄ Bengaluru", "12 (Jan–Dec 2025)", "2,309,231 (23,09,231)", "22.71%"],
        ["BOM–BLR", "Mumbai ⇄ Bengaluru", "12 (Jan–Dec 2025)", "1,987,047 (19,87,047)", "19.54%"],
        ["DEL–CCU", "Delhi ⇄ Kolkata", "12 (Jan–Dec 2025)", "1,397,161 (13,97,161)", "13.74%"],
        ["BLR–HYD", "Bengaluru ⇄ Hyderabad", "12 (Jan–Dec 2025)", "1,199,787 (11,99,787)", "11.80%"],
        ["Total Basket", "5 High-Density Trunk Corridors", "12 Months", "10,168,752 (1,01,68,752)", "100.00%"],
    ]
    build_academic_table(doc, dg_headers, dg_data, col_widths=[0.85, 1.35, 1.05, 1.45, 1.07])

    insert_figure(
        doc,
        "ss_dgca_route_weighting.jpg",
        "4.5",
        "Dashboard Official DGCA CY 2025 Aviation Context, Passenger Traffic Weights, and Route Share Distribution",
    )

    add_section_heading(doc, "4.5 Route-wise Analysis")
    add_p(
        doc,
        "To examine how price levels and index trajectories vary across geographical corridors, Table 4.6 combines the full-sample descriptive fare statistics across all 16 collection dates with the latest period (2026-11-01) route-level index metrics. Across the entire sample, Delhi–Bengaluru (DEL–BLR) recorded the highest overall median fare at ₹11,194.0 (mean ₹12,408.34, min ₹7,990.0, max ₹68,953.0), followed by Delhi–Kolkata (DEL–CCU) at ₹10,131.0, Mumbai–Bengaluru (BOM–BLR) at ₹7,365.0, Delhi–Mumbai (DEL–BOM) at ₹7,147.0, and short-haul Bengaluru–Hyderabad (BLR–HYD) at ₹6,473.0.",
    )
    add_p(
        doc,
        "In the latest collection period (1 November 2026, all booking windows combined), BLR–HYD exhibited the highest route index at 111.15 (representative fare ₹6,403 vs. base fare ₹5,761, +11.15%), DEL–CCU stood at 102.50 (₹10,256 vs. ₹10,006), DEL–BLR stood at 102.35 (₹12,810 vs. ₹12,515), DEL–BOM was slightly below base at 98.85 (₹7,868 vs. ₹7,959), and BOM–BLR recorded 90.50 (₹6,950 vs. ₹7,679).",
    )

    add_table_caption(doc, "4.6", "Descriptive Fare Statistics and Latest Period Route Index Across Monitored Domestic Trunk Corridors")
    rt_stat_headers = ["Route", "Real Obs.", "Overall Median", "Overall Mean", "Min Fare", "Max Fare", "Std. Dev.", "Latest Rep. Fare", "Base Rep. Fare", "Latest Index (11-01)"]
    rt_stat_data = [
        ["DEL → BOM", "3,670", "₹7,147", "₹8,200.97", "₹5,634", "₹60,133", "₹3,604.56", "₹7,868", "₹7,959", "98.85 (complete)"],
        ["DEL → BLR", "2,662", "₹11,194", "₹12,408.34", "₹7,990", "₹68,953", "₹3,894.80", "₹12,810", "₹12,515", "102.35 (complete)"],
        ["BOM → BLR", "2,384", "₹7,365", "₹8,287.46", "₹4,154", "₹52,122", "₹3,135.39", "₹6,950", "₹7,679", "90.50 (complete)"],
        ["DEL → CCU", "1,624", "₹10,131", "₹11,276.77", "₹5,958", "₹50,821", "₹3,347.67", "₹10,256", "₹10,006", "102.50 (complete)"],
        ["BLR → HYD", "1,385", "₹6,473", "₹8,159.71", "₹4,284", "₹45,336", "₹4,860.38", "₹6,403", "₹5,761", "111.15 (complete)"],
    ]
    build_academic_table(doc, rt_stat_headers, rt_stat_data, col_widths=[0.65, 0.48, 0.55, 0.60, 0.52, 0.55, 0.58, 0.58, 0.56, 0.70])

    add_p(
        doc,
        "Figure 4.6 illustrates the cross-corridor median fare comparison alongside official DGCA passenger shares, while Figure 4.7 shows the actual dashboard screenshot of the 'Route index (latest period)' bar chart and table on the left and the 'Route-level history' multi-line chart and summary statistics table on the right.",
    )
    insert_figure(
        doc,
        "fig4_3_route_dispersion.png",
        "4.6",
        "Median Airfare Comparison Across Five Target Domestic Corridors",
    )
    insert_figure(
        doc,
        "ss_route_index_history.jpg",
        "4.7",
        "Dashboard Route-wise Latest Period Index Comparison and Multi-Period Route History Visualization",
    )

    add_section_heading(doc, "4.6 Airline-wise Analysis")
    add_p(
        doc,
        "Table 4.7 details the distribution of the 11,725 real flight observations across all 11 airlines returned by Google Flights on the monitored corridors. Air India (4,275 observations, 36.46% share, median ₹9,192.0, mean ₹10,299.30) and IndiGo (4,096 observations, 34.93% share, median ₹7,636.0, mean ₹8,813.69) together account for 71.39% of all observed itineraries. Among low-cost carriers, Akasa Air accounted for 1,408 observations (12.01%, median ₹8,787.0), Air India Express for 1,149 observations (9.80%, median ₹8,311.0), and SpiceJet for 713 observations (6.08%, median ₹8,757.0). Regional carriers Alliance Air (39 observations, median ₹5,940.0) and Star Air (13 observations, median ₹9,750.0) offered competitive regional connections, while a small number of multi-stop codeshare itineraries involved international carriers (SriLankan, Emirates, Etihad, and Oman Air).",
    )

    add_table_caption(doc, "4.7", "Airline Carrier Observation Share and Fare Distribution Across Monitored Routes")
    al_headers = ["Airline Carrier", "Real Obs.", "Obs. Share (%)", "Median Fare (INR)", "Mean Fare (INR)", "Min Fare (INR)", "Max Fare (INR)", "Comparable (>=10 Obs)"]
    al_data = [
        ["Air India", "4,275", "36.46%", "₹9,192.0", "₹10,299.30", "₹5,048.0", "₹68,953.0", "Yes"],
        ["IndiGo", "4,096", "34.93%", "₹7,636.0", "₹8,813.69", "₹4,662.0", "₹33,853.0", "Yes"],
        ["Akasa Air", "1,408", "12.01%", "₹8,787.0", "₹9,551.40", "₹5,400.0", "₹41,506.0", "Yes"],
        ["Air India Express", "1,149", "9.80%", "₹8,311.0", "₹8,747.67", "₹4,473.0", "₹25,504.0", "Yes"],
        ["SpiceJet", "713", "6.08%", "₹8,757.0", "₹10,465.81", "₹4,154.0", "₹33,504.0", "Yes"],
        ["Alliance Air", "39", "0.33%", "₹5,940.0", "₹6,818.97", "₹4,284.0", "₹14,815.0", "Yes"],
        ["Star Air", "13", "0.11%", "₹9,750.0", "₹10,002.92", "₹6,194.0", "₹15,000.0", "Yes"],
        ["SriLankan", "11", "0.09%", "₹26,222.0", "₹27,103.18", "₹23,366.0", "₹37,015.0", "Yes (Codeshare)"],
        ["Emirates", "10", "0.09%", "₹32,165.5", "₹32,023.90", "₹28,890.0", "₹37,920.0", "Yes (Codeshare)"],
        ["Etihad", "10", "0.09%", "₹36,285.0", "₹36,213.80", "₹30,510.0", "₹45,336.0", "Yes (Codeshare)"],
        ["Oman Air", "1", "0.01%", "₹32,073.0", "₹32,073.00", "₹32,073.0", "₹32,073.0", "No (<10 Obs)"],
    ]
    build_academic_table(doc, al_headers, al_data, col_widths=[0.95, 0.55, 0.62, 0.72, 0.72, 0.65, 0.68, 0.88])

    add_p(
        doc,
        "In addition to cross-carrier comparisons, the system tracks exact price changes of the same scheduled flight (matching route, flight number, and departure travel date) observed across two successive collection dates. As summarized in Table 4.8, across 2,196 matched flight pairs, 954 pairs (43.44%) increased in price, 1,034 pairs (47.09%) decreased in price, and 208 pairs (9.47%) remained unchanged, yielding an overall median change of ₹0.00 (0.00%) and a mean percentage change of +6.91% driven by steep last-minute bucket jumps (such as AI 2678 on DEL–BOM rising from ₹10,305 to ₹60,133, or +483.53%, as departure approached).",
    )

    add_table_caption(doc, "4.8", "Flight-Level Repeated Price Change Summary Across Comparable Flight Pairs")
    pc_headers = ["Route Corridor", "Comparable Pairs", "Price Increased", "Price Decreased", "Price Unchanged", "Median Change (INR)", "Median Change (%)"]
    pc_data = [
        ["DEL → BOM", "727", "297", "350", "80", "₹0.0", "0.00%"],
        ["DEL → BLR", "525", "282", "172", "71", "+₹217.0", "+2.31%"],
        ["BOM → BLR", "448", "135", "287", "26", "-₹422.0", "-6.12%"],
        ["DEL → CCU", "299", "108", "166", "25", "-₹263.0", "-2.75%"],
        ["BLR → HYD", "197", "132", "59", "6", "+₹681.0", "+13.04%"],
        ["All Routes Combined", "2,196", "954", "1,034", "208", "₹0.0", "0.00% (Mean: +6.91%)"],
    ]
    build_academic_table(doc, pc_headers, pc_data, col_widths=[0.95, 0.80, 0.75, 0.75, 0.75, 0.85, 0.92])

    add_p(
        doc,
        "Figure 4.8 illustrates the airline observation share distribution chart, while Figure 4.9 presents the actual dashboard screenshot showing the 'Airlines' comparison panel on the left and the 'Price changes of the same flight' panel (displaying 2,196 comparable pairs, ₹0 median change, 0.00% median percentage change, and 954 / 1034 / 208 up/down/same counts) on the right.",
    )
    insert_figure(
        doc,
        "fig4_4_airline_share.png",
        "4.8",
        "Airline Observation Share Distribution on Monitored Domestic Corridors",
    )
    insert_figure(
        doc,
        "ss_airlines_price_changes.jpg",
        "4.9",
        "Dashboard Airline Fare Comparison and Repeated Flight-Level Price Change Analysis Panel",
    )

    add_section_heading(doc, "4.7 Advance-booking Analysis")
    add_p(
        doc,
        "To evaluate how ticket prices evolve as a function of advance-booking lead time, Table 4.9 summarizes the empirical fare distribution across the five standardized booking windows: T+1, T+7, T+15, T+30, and T+45. The data confirm a non-monotonic 'J-curve' booking profile characteristic of airline revenue management systems. Last-minute next-day bookings (T+1) command the highest median fare at ₹9,181.0 (mean ₹10,690.97, max ₹68,953.0, standard deviation ₹5,223.99) as discounted economy buckets close and urgent business demand dominates. Fares decline at T+7 (median ₹8,372.0) and reach their most competitive sweet spot at the two-week horizon T+15 (median ₹7,627.0, mean ₹9,096.51)—representing a 16.93% median savings compared to T+1. At T+30, median fares rise to ₹8,962.0 before moderating at T+45 to ₹7,907.0 (mean ₹8,585.64, lowest standard deviation ₹2,478.81).",
    )

    add_table_caption(doc, "4.9", "Advance-Booking Window Lead-Time Fare Dynamics and Yield Metrics")
    bw_headers = ["Booking Window", "Lead Time Horizon", "Real Obs.", "Median Fare (INR)", "Mean Fare (INR)", "Min Fare (INR)", "Max Fare (INR)", "Std. Dev. (INR)", "vs. T+1 Median"]
    bw_data = [
        ["T+1", "1 Day Prior (Next Day)", "2,643", "₹9,181.0", "₹10,690.97", "₹4,678.0", "₹68,953.0", "₹5,223.99", "Baseline (Peak)"],
        ["T+7", "7 Days Prior (1 Week)", "2,533", "₹8,372.0", "₹9,189.33", "₹4,154.0", "₹40,648.0", "₹3,637.33", "-8.81%"],
        ["T+15", "15 Days Prior (2 Weeks)", "2,469", "₹7,627.0", "₹9,096.51", "₹4,284.0", "₹37,825.0", "₹3,814.88", "-16.93% (Optimal)"],
        ["T+30", "30 Days Prior (1 Month)", "2,626", "₹8,962.0", "₹9,910.48", "₹4,473.0", "₹38,309.0", "₹4,171.48", "-2.39%"],
        ["T+45", "45 Days Prior (6 Weeks)", "1,454", "₹7,907.0", "₹8,585.64", "₹4,784.0", "₹41,506.0", "₹2,478.81", "-13.88%"],
    ]
    build_academic_table(doc, bw_headers, bw_data, col_widths=[0.55, 0.90, 0.50, 0.68, 0.68, 0.58, 0.60, 0.62, 0.66])

    add_p(
        doc,
        "Figure 4.10 visualizes the empirical booking lead-time curve comparing median and mean fares across the five advance-booking windows.",
    )
    insert_figure(
        doc,
        "fig4_2_lead_time_curve.png",
        "4.10",
        "Empirical Booking Lead-Time Curve Across Advance Horizons (T+1 to T+45)",
    )

    add_section_heading(doc, "4.8 User Interface Screenshots")
    add_p(
        doc,
        "In addition to the visual analytical panels presented in Sections 4.1 through 4.6, the dashboard includes a dedicated 'Observations (Cleaned individual flight fares)' explorer at the bottom of the workspace, shown in Figure 4.11. This interactive table enables users to inspect individual validated flight records by typing a free-text query in the Search box (filtering by flight number, airline, or aircraft model) and selecting specific Airline, Collection date, and Data type ('Real SerpApi observations' or 'Synthetic estimates') dropdown filters. As demonstrated in Figure 4.11, the table displays the exact collection timestamp (2026-11-01 21:40:13), route (BLR → HYD), window (T+1), travel date (2026-11-02), airline (IndiGo and Air India Express), flight number (6E 356, 6E 7215, IX 1250, IX 2051, etc.), departure time, stops, and INR fare, alongside a one-click CSV download button.",
    )
    insert_figure(
        doc,
        "ss_observations_table.jpg",
        "4.11",
        "Dashboard Cleaned Individual Flight Fare Observations Table with Search Filters and CSV Export",
    )

    add_p(
        doc,
        "Table 4.10 summarizes all implemented dashboard functional panels, their interactive UI controls, backing Flask REST endpoints, and corresponding screenshot figures in this chapter.",
    )
    add_table_caption(doc, "4.10", "Summary of Implemented Dashboard Modules, Interactive Controls, and CSV Export Endpoints")
    ui_headers = ["Dashboard Module", "Key Interactive Controls & Visual Elements", "REST API / CSV Endpoint", "Report Figure"]
    ui_data = [
        ["Header, Global Filters & KPI Cards", "Frequency, Route, Window, Airline, Series, Date Range, Collect Button, 8 KPI Cards", "/api/index, /api/collect", "Figure 4.2"],
        ["Index Trend Visualization", "Series toggle (Real / Reference / DGCA Weighted), Chart.js line graph, CSV export", "/api/index, /api/export/index.csv", "Figure 4.4"],
        ["DGCA Aviation Context & Weights", "4 DGCA KPI cards, CY 2025 city-pair weight table, Traffic Share donut chart", "/api/dgca-summary, /api/export/dgca-weights.csv", "Figure 4.5"],
        ["Route Index & Multi-Period History", "Latest period route bar chart & table, Multi-period route line chart & fare stats", "/api/routes, /api/export/route-index.csv", "Figure 4.7"],
        ["Airlines & Same-Flight Price Changes", "Airline horizontal bar chart & table, 2,196 matched flight pairs price-change table", "/api/airlines, /api/price-changes", "Figure 4.9"],
        ["Data Quality & Coverage Audit", "Raw/Cleaned/Duplicate/Invalid counters, 10-step audit table, 25-cell grid, Run log", "/api/data-quality", "Figure 4.1"],
        ["Cleaned Observations Explorer", "Free-text search, Airline/Date/Data-type dropdowns, Paginated table, CSV export", "/api/observations, /api/export/observations.csv", "Figure 4.11"],
    ]
    build_academic_table(doc, ui_headers, ui_data, col_widths=[1.25, 2.15, 1.52, 0.85])

    add_section_heading(doc, "4.9 Testing and Validation")
    add_p(
        doc,
        "Comprehensive verification was performed across both the graphical user interface and the backend Python pipeline. Table 4.11 documents the GUI usability and responsiveness validation across the seven interactive dashboard modules. Table 4.12 summarizes representative test cases from the 95-test automated unittest suite (executed via python -m unittest discover -s tests -v), which uses saved JSON fixtures (tests/fixtures/) so that all 95 tests run offline in under 4 seconds with a 100% pass rate and zero live SerpApi quota consumption.",
    )

    add_table_caption(doc, "4.11", "Graphical User Interface (GUI) Usability and Responsiveness Validation")
    gui_headers = ["UI Module", "Test Description", "Expected Behavior", "Actual Observed Output", "Status"]
    gui_data = [
        ["Global Filter Bar", "Select Route, Window, Airline, and Date Range", "All charts, KPI cards, and tables update dynamically", "Instant asynchronous re-render without page reload", "PASSED"],
        ["Series Mode Switcher", "Toggle Real-Only vs. Real+Synthetic vs. DGCA Weighted", "Warning banner and dashed synthetic markers toggle cleanly", "Warning banner and hollow triangle markers rendered", "PASSED"],
        ["Collect Latest Fares Button", "Trigger live collection or inspect lock status", "Button shows progress state and prevents concurrent runs", "Lock check and status toast notifications verified", "PASSED"],
        ["Route & Airline Charts", "Hover tooltips and responsive canvas scaling", "Exact INR fares, index values, and shares shown on hover", "Crisp Chart.js tooltips and responsive layout verified", "PASSED"],
        ["Observations Search Table", "Filter by flight number, airline, date, and data type", "Table rows filter immediately to matching flight records", "Filtered BLR→HYD T+1 IndiGo/IX rows accurately", "PASSED"],
        ["1-Click CSV Exports", "Download CSV from any of the 7 export buttons", "UTF-8 BOM encoded CSV opens in Excel with ₹ symbol intact", "All 7 CSV streams opened in Excel without garbled characters", "PASSED"],
    ]
    build_academic_table(doc, gui_headers, gui_data, col_widths=[1.05, 1.30, 1.35, 1.42, 0.65])

    add_table_caption(doc, "4.12", "Functional, Data Quality, and Security Verification Test Cases")
    tc_headers = ["TC ID", "Test Suite Module", "Test Scenario", "Input / Fixture Data", "Expected Result", "Status"]
    tc_data = [
        ["TC_01", "test_collector.py", "Parse valid SerpApi response", "serpapi_del_bom.json fixture", "Extracts best & other flights with SHA-256 IDs", "PASSED"],
        ["TC_02", "test_collector.py", "Quota exhaustion pre-check", "serpapi_quota.json (0 credits left)", "Aborts run before querying flights; logs warning", "PASSED"],
        ["TC_03", "test_collector.py", "API key redaction in logs", "Simulated HTTP error containing api_key", "API key replaced with *** in log output", "PASSED"],
        ["TC_04", "test_storage_cleaning.py", "Atomic write under file lock", "Simulated PermissionError on os.replace", "Retries with backoff and preserves previous file", "PASSED"],
        ["TC_05", "test_storage_cleaning.py", "10-step cleaning & deduplication", "16,584 raw rows with 65 invalid & 4,119 repeats", "Outputs 12,400 cleaned rows and 4,184 rejected rows", "PASSED"],
        ["TC_06", "test_fill_missing_dates.py", "Synthetic gap interpolation", "Uncollected dates between real collection dates", "Generates 675 SYNTHETIC_INTERPOLATED rows", "PASSED"],
        ["TC_07", "test_index_pipeline.py", "Real-only provenance isolation", "Mixed dataset (11,725 real + 675 synthetic)", "Real index ignores all 675 synthetic rows completely", "PASSED"],
        ["TC_08", "test_index_pipeline.py", "Base date Jevons normalization", "Base period 2026-10-18 (25/25 cells covered)", "Base index equals 100.00; status = 'ok'", "PASSED"],
        ["TC_09", "test_backtest.py", "DGCA CY 2025 traffic weighting", "12 monthly DGCA files (10,168,752 passengers)", "Weights sum to 1.0000; r = 0.938, MAD = 2.60 pts", "PASSED"],
        ["TC_10", "test_app.py", "Flask API & CSV export routes", "GET /api/index, /api/data-quality, /api/export/*.csv", "HTTP 200 OK with valid JSON and UTF-8 BOM CSV", "PASSED"],
    ]
    build_academic_table(doc, tc_headers, tc_data, col_widths=[0.55, 1.05, 1.15, 1.15, 1.25, 0.62])

    add_section_heading(doc, "4.10 Challenges and Observations")
    add_p(
        doc,
        "During the implementation and empirical operation of the Airfare Price Index system, five key technical and analytical observations were documented:",
    )
    add_p(
        doc,
        "Same-Day Cached API Responses (4,119 Duplicates): Running multiple collection tests within a short interval on the same calendar day caused SerpApi to return identical cached Google Flights results. Without Step 10 (same-day snapshot deduplication), these 4,119 repeated rows would have artificially inflated cell sample sizes and biased flight-level price change counts toward zero.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "Positive Skewness and Luxury Fare Outliers: Individual economy search results occasionally included multi-stop or last-seat itineraries exceeding ₹60,000 (up to ₹68,953 on DEL–BLR), whereas typical non-stop fares clustered between ₹6,400 and ₹11,200. Using the statistical median per cell combined with the Jevons geometric mean prevented single outlier flights from distorting the index.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "Evolution of Basket Coverage When Adding T+45: Early collection runs (27 September to 17 October 2026) sampled four windows (20/25 cells, 80% coverage). Once T+45 was added on 18 October 2026, all 25/25 cells achieved 100% coverage. Anchoring the base period to 2026-10-18 = 100.0 eliminated missing-base-cell gaps while preserving earlier dates with a clear 'partial_coverage' status.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Reconciliation of Interim vs. Latest Dataset Snapshots: As daily collection progressed from 18 October (8,678 raw / 4,494 cleaned) to late October (15,165 raw / 10,981 cleaned, MAD = 2.71 pts across 14 dates) and 1 November 2026 (16,584 raw / 12,400 cleaned [11,725 real + 675 synthetic], MAD = 2.60 pts across 16 dates), automated pipeline regeneration ensured that all reports and dashboard views remained mutually consistent. Note that one static explanatory note box in the HTML template still mentions the 14-date interim spread (2.73 pts), while the live KPI card above it dynamically displays the updated 16-date MAD of 2.60 pts.",
        bold_prefix="4. ",
    )
    add_p(
        doc,
        "Clear Separation of Weight Sensitivity vs. Fare Back-Testing: Official CY 2025 DGCA passenger traffic counts (10,168,752 passengers) enabled rigorous route-weight sensitivity analysis (r = 0.938), whereas external fare back-testing remains marked as 'pending' in backtest_report.json because the DGCA does not publish a daily route-by-window reference fare dataset.",
        bold_prefix="5. ",
    )

    add_p(
        doc,
        "Table 4.13 consolidates the final empirical metrics and analytical findings of the project.",
    )
    add_table_caption(doc, "4.13", "Consolidated Summary of Empirical Findings and Prototype Index Performance")
    sum_headers = ["Analytical Dimension / Parameter", "Verified Final Project Value", "Methodological & Operational Interpretation"]
    sum_data = [
        ["Live Data Source", "Google Flights via SerpApi", "Single authorized API source; one-way economy fares in INR"],
        ["Monitored Basket Structure", "5 Routes x 5 Windows = 25 Cells", "DEL-BOM, DEL-BLR, BOM-BLR, DEL-CCU, BLR-HYD across T+1, 7, 15, 30, 45"],
        ["Total Raw Observations", "16,584 rows", "15,909 raw SerpApi records + 675 synthetic reference estimates"],
        ["Rejected Rows Archived", "4,184 rows (25.23%)", "4,119 same-day snapshot duplicates + 65 incomplete legacy rows"],
        ["Valid Cleaned Rows", "12,400 rows (74.77%)", "11,725 real SerpApi observations (16 dates) + 675 synthetic rows (27 dates)"],
        ["Base Period & Base Fare", "2026-10-18 = 100.0 (₹8,489.20)", "Earliest date with complete 100% basket coverage (25/25 cells)"],
        ["Latest Daily Index (2026-11-01)", "100.85 (+0.85% vs base, ₹8,561.53)", "Full 25/25 cell coverage (902 new fares collected on 2026-11-01)"],
        ["Peak Daily Index Observed", "111.85 on 2026-10-16 (+11.85%)", "Captured pre-Diwali festive demand surge (rep. fare ₹9,594.46)"],
        ["DGCA CY 2025 Monitored Traffic", "10,168,752 passengers", "DEL-BOM (32.21%), DEL-BLR (22.71%), BOM-BLR (19.54%), DEL-CCU (13.74%), BLR-HYD (11.80%)"],
        ["Weighted vs. Unweighted Tracking", "r = 0.938, MAD = 2.60 pts", "Strong directional agreement across all 16 real collection dates"],
        ["Optimal Advance Booking Window", "T+15 (Median ₹7,627.0)", "Saves 16.93% compared to last-minute T+1 bookings (Median ₹9,181.0)"],
        ["Same-Flight Repeated Pairs", "2,196 matched pairs", "954 up, 1,034 down, 208 unchanged; Median change ₹0 (0.00%), Mean +6.91%"],
        ["Automated Unit Test Suite", "95 unit tests (100% pass rate)", "Offline fixture-based validation with zero API credit consumption"],
    ]
    build_academic_table(doc, sum_headers, sum_data, col_widths=[1.55, 1.55, 2.67])

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER V – CONCLUSION AND FUTURE SCOPE
    # -----------------------------------------------------------------------
    print("Writing Chapter V – Conclusion and Future Scope...")
    add_chapter_title(doc, "CHAPTER V – CONCLUSION AND FUTURE SCOPE")

    add_section_heading(doc, "5.1 Conclusion")
    add_p(
        doc,
        "This project designed, implemented, and empirically validated an end-to-end academic prototype Airfare Price Index for India. Addressing the inability of traditional monthly retail price surveys to capture high-frequency, lead-time dependent airline tariff movements, the system establishes a reproducible seven-stage pipeline that collects advertised one-way economy fares from Google Flights through the SerpApi service across five major domestic trunk routes (DEL–BOM, DEL–BLR, BOM–BLR, DEL–CCU, and BLR–HYD) and five advance-booking windows (T+1, T+7, T+15, T+30, and T+45).",
    )
    add_p(
        doc,
        "Across active collection runs through 1 November 2026, the platform ingested 16,584 raw rows and applied a 10-step validation and deduplication pipeline that isolated 4,119 same-day snapshot duplicates and 65 incomplete rows into an auditable rejection store, yielding 12,400 valid records (11,725 real SerpApi observations across 16 collection dates and 675 clearly labelled synthetic reference estimates across 27 uncollected dates). Using cell medians and the ILO/IMF-recommended Jevons geometric mean formula anchored to 18 October 2026 = 100.0 (25/25 cells), the daily index captured the pre-Diwali surge (peaking at 111.85 on 16 October 2026) and stood at 100.85 (+0.85% vs. base) on 1 November 2026. Integrating 10,168,752 scheduled passengers from official CY 2025 DGCA statistics demonstrated strong consistency between the unweighted and traffic-weighted indices (r = 0.938, MAD = 2.60 index points). Presented through an interactive Flask 3.1 web dashboard and verified by 95 offline unit tests, the project demonstrates a transparent, practical methodology for digital airfare indexation.",
    )

    add_section_heading(doc, "5.2 Project Limitations")
    add_p(
        doc,
        "In accordance with rigorous academic transparency, the following limitations of the prototype are explicitly noted:",
    )
    add_p(
        doc,
        "Academic Prototype (Not an Official CPI): The system is an educational prototype and is not an official Consumer Price Index published or endorsed by MoSPI, NSO, RBI, or DGCA.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "Advertised Search Fares vs. Completed Ticket Sales: SerpApi Google Flights results reflect offered economy fares for a single adult traveller rather than actual ticket sales volumes, realized airline yields, or ancillary baggage/seat fees.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "Single Live Data Source and Five-Route Scope: All live fares come from Google Flights via SerpApi across five metropolitan trunk corridors; direct scraping of individual airline/OTA portals and Tier-2/Tier-3 regional UDAN routes are outside the current scope.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Limited Historical Span and Pending Fare Back-Test: The real dataset currently spans 16 collection dates between 27 September and 1 November 2026. While official DGCA passenger traffic weights are integrated, external fare back-testing remains pending until an official reference fare dataset is supplied.",
        bold_prefix="4. ",
    )
    add_p(
        doc,
        "Synthetic Reference Series Limitation: The 675 synthetic interpolated rows only bridge visual gaps between collection dates in the reference view and do not represent actual historical market movements on uncollected days.",
        bold_prefix="5. ",
    )

    add_section_heading(doc, "5.3 Future Scope")
    add_p(
        doc,
        "The modular architecture of the platform supports several high-value extensions for future research:",
    )
    add_p(
        doc,
        "Expansion to Bidirectional and Regional City Pairs: Extending the route basket to include return directions (e.g., BOM–DEL, BLR–DEL) and Tier-2/Tier-3 regional airports to achieve comprehensive national network coverage.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "External Fare Back-Testing and CPI Transport Comparison: Importing official DGCA fare bands or MoSPI CPI Air Transport sub-indices once multi-month continuous collection history is accumulated.",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "Dedicated SQLite / PostgreSQL Database Backend: Migrating from CSV/JSON tabular files to a full relational database engine with indexed time-series queries as observation volume scales beyond 100,000 rows.",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Machine Learning Fare Forecasting and Anomaly Detection: Training time-series and gradient-boosted models (ARIMA, Prophet, XGBoost) on accumulated route-by-window histories to forecast short-term fare surges and alert consumers.",
        bold_prefix="4. ",
    )

    add_section_heading(doc, "5.4 Applications")
    add_p(
        doc,
        "Economic and Inflation Research: Provides researchers and statistical students with a live, transparent testbed for studying high-frequency digital price index construction alongside official CPI methods.",
        bold_prefix="1. ",
    )
    add_p(
        doc,
        "Consumer Advance-Booking Guidance: Empowers travellers with empirical booking-window insights (such as the 16.93% median fare reduction observed at T+15 relative to T+1).",
        bold_prefix="2. ",
    )
    add_p(
        doc,
        "Corporate Travel Cost Benchmarking: Assists organizations in monitoring route-specific fare inflation across key commercial corridors (DEL–BOM, DEL–BLR, BOM–BLR, DEL–CCU, BLR–HYD).",
        bold_prefix="3. ",
    )
    add_p(
        doc,
        "Data Engineering Teaching Platform: Serves as a complete, unit-tested reference architecture demonstrating API ingestion, atomic storage, 10-step data cleaning, Jevons indexation, and Flask dashboard visualization.",
        bold_prefix="4. ",
    )

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # REFERENCES (IEEE Style)
    # -----------------------------------------------------------------------
    print("Writing References...")
    add_chapter_title(doc, "REFERENCES")

    refs = [
        "[1] International Monetary Fund, International Labour Organization, Eurostat, OECD, United Nations, and World Bank, Consumer Price Index Manual: Concepts and Methods. Washington, DC, USA: International Monetary Fund, 2020. [Online]. Available: https://www.imf.org/en/Data/Statistics/cpi-manual",
        "[2] Ministry of Statistics and Programme Implementation (MoSPI), Consumer Price Index: Base 2012=100 – Concepts, Sources and Methods. New Delhi, India: Government of India, 2015. [Online]. Available: https://mospi.gov.in",
        "[3] P. P. Belobaba, “Application of a probabilistic decision model to airline seat inventory control,” Operations Research, vol. 37, no. 2, pp. 183–197, Mar.–Apr. 1989, doi: 10.1287/opre.37.2.183.",
        "[4] K. T. Talluri and G. J. van Ryzin, The Theory and Practice of Revenue Management. New York, NY, USA: Springer, 2004, doi: 10.1007/b139000.",
        "[5] Directorate General of Civil Aviation (DGCA), Monthly City-Pair Scheduled Domestic Passenger Traffic Statistics (Calendar Year 2025). New Delhi, India: Ministry of Civil Aviation, Government of India, 2026. [Online]. Available: https://www.dgca.gov.in",
        "[6] A. Cavallo and R. Rigobon, “The Billion Prices Project: Using online prices for measurement and research,” Journal of Economic Perspectives, vol. 30, no. 2, pp. 151–178, Spring 2016, doi: 10.1257/jep.30.2.151.",
        "[7] M. Alderighi, A. Cento, and P. Nijkamp, “Competition in European aviation: Pricing strategies and market structure,” Journal of Air Transport Management, vol. 18, no. 1, pp. 1–6, Jan. 2012, doi: 10.1016/j.jairtraman.2011.06.003.",
        "[8] S. R. Zanwar, U. B. Shinde, and A. S. Narote, “Hybrid optimization and effectual classification for high recognitions in OCR systems,” Journal of The Institution of Engineers (India): Series B, vol. 102, no. 5, pp. 969–977, Oct. 2021, doi: 10.1007/s40031-021-00604-7.",
        "[9] A. S. Gavali and S. Kakarwal, “Enhancing early action prediction in videos through temporal composition of sub-actions,” Multimedia Tools and Applications, vol. 84, no. 5, pp. 4253–4281, Feb. 2025, doi: 10.1007/s11042-024-18870-0.",
        "[10] J. M. Wooldridge, Introductory Econometrics: A Modern Approach, 7th ed. Boston, MA, USA: Cengage Learning, 2020.",
        "[11] U.S. Bureau of Labor Statistics (BLS), “Measuring price change in the Consumer Price Index: Airline fares,” Handbook of Methods, U.S. Department of Labor, Washington, DC, USA, 2022. [Online]. Available: https://www.bls.gov/cpi/factsheets/airline-fares.htm",
        "[12] Office for National Statistics (ONS), “Research indices using web-scraped airfare price data,” Methodological Research Paper, Newport, UK, 2021. [Online]. Available: https://www.ons.gov.uk",
        "[13] W. E. Diewert, “Axiomatic and economic approaches to elementary price indexes,” Review of Income and Wealth, vol. 41, no. 1, pp. 1–25, Mar. 1995, doi: 10.1111/j.1475-4991.1995.tb00104.x.",
        "[14] M. Armstrong, “Competition in two-sided markets,” RAND Journal of Economics, vol. 37, no. 3, pp. 668–691, Autumn 2006.",
        "[15] W. McKinney, Python for Data Analysis: Data Wrangling with pandas, NumPy, and Jupyter, 3rd ed. Sebastopol, CA, USA: O'Reilly Media, 2022.",
        "[16] M. Grinberg, Flask Web Development: Developing Web Applications with Python, 2nd ed. Sebastopol, CA, USA: O'Reilly Media, 2018.",
        "[17] O. Etzioni, C. A. Knoblock, R. Tuchinda, and A. Yates, “To buy or not to buy: Mining airfare data to minimize ticket purchase price,” in Proc. 9th ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining (KDD), Washington, DC, USA, 2003, pp. 119–128.",
        "[18] A. Cavallo, “Scraped data and sticky prices,” Review of Economics and Statistics, vol. 100, no. 1, pp. 105–119, Mar. 2018, doi: 10.1162/REST_a_00652.",
        "[19] SerpApi LLC, “Google Flights API Documentation,” 2026. [Online]. Available: https://serpapi.com/google-flights-api",
        "[20] Pallets Projects, “Flask 3.1 Official Documentation,” 2026. [Online]. Available: https://flask.palletsprojects.com",
    ]
    for ref_str in refs:
        add_p(doc, ref_str, indent=False, space_after=6)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # APPENDICES
    # -----------------------------------------------------------------------
    print("Writing Appendices...")
    add_chapter_title(doc, "APPENDICES")

    add_section_heading(doc, "Appendix - I: Important Source Code")
    add_p(
        doc,
        "A1.1 Elementary Jevons Aggregate Index Engine (analysis/calculate_index.py):",
        indent=False,
        space_after=4,
    )
    add_code_block(
        doc,
        """def _aggregate_cells(cell_rows, base_lookup, expected_cells):
    matched = []
    for row in cell_rows:
        key = (row["route"], int(row["advance_days"]))
        base_fare = base_lookup.get(key)
        if base_fare is not None and base_fare > 0 and row["representative_fare"] > 0:
            matched.append((row["representative_fare"], base_fare))

    cells_covered = len(matched)
    coverage_ratio = round(cells_covered / expected_cells, 4) if expected_cells else 0.0
    if coverage_ratio < config.MIN_BASKET_COVERAGE or cells_covered == 0:
        return None, None, None, cells_covered, coverage_ratio, "insufficient_data"

    # Unweighted Jevons geometric mean of cell relatives
    log_relatives = [math.log(cur / base) for cur, base in matched]
    price_index = round(100.0 * math.exp(sum(log_relatives) / cells_covered), 2)
    rep_fare = round(math.exp(sum(math.log(cur) for cur, _ in matched) / cells_covered), 2)
    base_rep_fare = round(math.exp(sum(math.log(base) for _, base in matched) / cells_covered), 2)
    status = "ok" if cells_covered == expected_cells else "partial_coverage"
    return price_index, rep_fare, base_rep_fare, cells_covered, coverage_ratio, status""",
    )

    add_p(
        doc,
        "A1.2 10-Step Data Cleaning and Deduplication Pipeline (analysis/clean_data.py):",
        indent=False,
        space_after=4,
    )
    add_code_block(
        doc,
        """SNAPSHOT_KEY_FIELDS = (
    "collection_date", "route", "travel_date", "airline", "flight_number",
    "segment_flight_numbers", "departure_time", "arrival_time", "stops",
    "total_fare", "currency", "data_type",
)

def deduplicate_same_day_snapshots(valid_rows):
    seen_keys = set()
    kept_rows, duplicate_rows = [], []
    for row in valid_rows:
        key = tuple(str(row.get(f, "")).strip() for f in SNAPSHOT_KEY_FIELDS)
        if key in seen_keys:
            dup = dict(row)
            dup["rejection_reason"] = "same_day_snapshot_duplicate"
            duplicate_rows.append(dup)
        else:
            seen_keys.add(key)
            kept_rows.append(row)
    return kept_rows, duplicate_rows""",
    )

    add_p(
        doc,
        "A1.3 Key Pipeline Execution Commands (update_project.py & unittest):",
        indent=False,
        space_after=4,
    )
    add_code_block(
        doc,
        """# 1. Preview planned 25 SerpApi searches without using API quota
python update_project.py --dry-run

# 2. Rebuild cleaning, analysis, index, and DGCA weighting from stored data
python update_project.py --skip-collection

# 3. Run full live collection + pipeline rebuild
python update_project.py

# 4. Launch Flask interactive dashboard (http://127.0.0.1:5000)
python app.py

# 5. Execute offline automated unit test suite (95 tests)
python -m unittest discover -s tests -v""",
    )

    add_section_heading(doc, "Appendix - II: Publications")
    add_p(
        doc,
        "Manuscript Title: “Automated High-Frequency Airfare Price Indexation for Indian Domestic Aviation Using Digital APIs and Civil Aviation Passenger Statistics”",
        indent=False,
    )
    add_p(
        doc,
        "Authors: Rohan Agale, Vaishnavi Kharge, and Prof. Karwande (Department of Artificial Intelligence and Data Science, CSMSS Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar).",
        indent=False,
    )
    add_p(
        doc,
        "Status: Manuscript prepared for departmental seminar review and conference submission [To be verified upon formal publication].",
        indent=False,
    )

    add_section_heading(doc, "Appendix - III: Courses and Certifications")
    add_p(
        doc,
        "Relevant technical coursework and certifications undertaken by the project candidates in support of this mini-project:",
        indent=False,
    )
    add_p(doc, "1. Python for Data Science, Pandas, and Statistical Analysis.", indent=False)
    add_p(doc, "2. Web Application Development using Python Flask and RESTful APIs.", indent=False)
    add_p(doc, "3. Relational Database Design, SQLite, and Data Cleaning Pipelines.", indent=False)
    add_p(doc, "[Individual candidate certificate copies to be attached at submission]", indent=False)

    add_section_heading(doc, "Appendix - IV: Plagiarism Report")
    add_p(
        doc,
        "This is to certify that this seminar and mini-project report entitled “DEVELOPMENT OF AN AIRFARE PRICE INDEX FOR INDIA” submitted by Mr. Rohan Agale (PRN No.: 25025331119955025) and Ms. Vaishnavi Kharge (PRN No.: 2502533111995507) has been prepared in accordance with the academic integrity guidelines of Dr. Babasaheb Ambedkar Technological University (DBATU), Lonere, and CSMSS Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar. All external data sources, statistical manuals, and research publications have been formally cited.",
        indent=True,
    )
    add_p(
        doc,
        "Plagiarism Verification Status: ___________________ [Official Turnitin / DrillBit Similarity Certificate to be attached prior to final university submission].",
        indent=False,
        space_after=24,
    )

    p_sig_end = doc.add_paragraph()
    p_sig_end.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_sig_end.paragraph_format.line_spacing = 1.35
    p_sig_end.paragraph_format.first_line_indent = Inches(0)
    r_se = p_sig_end.add_run(
        "Mr. Rohan Agale (PRN: 25025331119955025)\n"
        "Ms. Vaishnavi Kharge (PRN: 2502533111995507)\n"
        "(Candidate Signatures)"
    )
    r_se.font.name = "Times New Roman"
    r_se.font.size = Pt(11.5)
    r_se.font.bold = True

    print(f"Saving initial Word document to: {OUTPUT_DOCX}")
    doc.save(OUTPUT_DOCX)
    return OUTPUT_DOCX


def sync_exact_page_numbers_and_export_pdf(docx_path, pdf_path):
    print("Launching Microsoft Word COM automation to synchronize exact page numbers and export PDF...")
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        wdoc = word.Documents.Open(os.path.abspath(docx_path))
        wdoc.Repaginate()

        # wdActiveEndAdjustedPageNumber = 1, wdActiveEndPageNumber = 3
        # Map paragraph text prefixes to their exact adjusted page numbers in Word
        heading_pages = {}
        fig_pages = {}
        tbl_pages = {}

        Roman_map = {1: "i", 2: "ii", 3: "iii", 4: "iv", 5: "v", 6: "vi", 7: "vii", 8: "viii", 9: "ix", 10: "x", 11: "xi", 12: "xii", 13: "xiii", 14: "xiv"}

        for p in wdoc.Paragraphs:
            # Skip any paragraph located inside a table (wdWithInTable = 12)
            if p.Range.Information(12):
                continue
            txt = p.Range.Text.strip()
            if not txt:
                continue
            sec_num = p.Range.Information(2)  # wdActiveEndSectionNumber = 2
            adj_page = p.Range.Information(1)  # wdActiveEndAdjustedPageNumber = 1
            page_str = Roman_map.get(adj_page, str(adj_page)) if sec_num == 1 else str(adj_page)

            if txt in (
                "THESIS APPROVAL CERTIFICATE",
                "CERTIFICATE",
                "ACKNOWLEDGEMENT",
                "ABSTRACT",
                "LIST OF ABBREVIATIONS",
                "LIST OF FIGURES",
                "LIST OF TABLES",
                "CHAPTER I – INTRODUCTION",
                "CHAPTER II – LITERATURE SURVEY",
                "CHAPTER III – METHODOLOGY",
                "CHAPTER IV – RESULTS AND DISCUSSION",
                "CHAPTER V – CONCLUSION AND FUTURE SCOPE",
                "REFERENCES",
                "APPENDICES",
            ) or txt[:4] in ("1.1 ", "1.2 ", "1.3 ", "1.4 ", "1.5 ", "1.6 ", "1.7 ", "2.1 ", "2.2 ", "2.3 ", "2.4 ", "2.5 ", "3.1 ", "3.2 ", "3.3 ", "3.4 ", "3.5 ", "3.6 ", "3.7 ", "3.8 ", "3.9 ", "4.1 ", "4.2 ", "4.3 ", "4.4 ", "4.5 ", "4.6 ", "4.7 ", "4.8 ", "4.9 ", "5.1 ", "5.2 ", "5.3 ", "5.4 ") or txt.startswith("3.10 ") or txt.startswith("4.10 ") or txt.startswith("Appendix - "):
                if txt not in heading_pages:
                    heading_pages[txt] = page_str

            if txt.startswith("Figure ") and ":" in txt:
                fnum = txt.split(":")[0].replace("Figure ", "").strip()
                if len(fnum) <= 5 and fnum[0].isdigit():
                    fig_pages[fnum] = page_str

            if txt.startswith("Table ") and ":" in txt:
                tnum = txt.split(":")[0].replace("Table ", "").strip()
                if len(tnum) <= 5 and tnum[0].isdigit():
                    tbl_pages[tnum] = page_str

        wdoc.Close(SaveChanges=False)
    finally:
        word.Quit()

    print("Collected exact page numbers from Word layout engine:")
    print("  Headings:", heading_pages)
    print("  Figures:", fig_pages)
    print("  Tables:", tbl_pages)

    # Now update TOC, LOF, and LOT tables in python-docx with exact page numbers
    doc = docx.Document(docx_path)
    # Table 2 is TOC, Table 4 is LOF, Table 5 is LOT (0: Approval sigs, 1: Cert sigs, 2: TOC, 3: Abbrev, 4: LOF, 5: LOT)
    toc_tbl = doc.tables[2]
    lof_tbl = doc.tables[4]
    lot_tbl = doc.tables[5]

    toc_lookup = {
        "Thesis Approval Certificate": "THESIS APPROVAL CERTIFICATE",
        "Certificate": "CERTIFICATE",
        "Acknowledgement": "ACKNOWLEDGEMENT",
        "Abstract": "ABSTRACT",
        "List of Abbreviations": "LIST OF ABBREVIATIONS",
        "List of Figures": "LIST OF FIGURES",
        "List of Tables": "LIST OF TABLES",
        "CHAPTER I – INTRODUCTION": "CHAPTER I – INTRODUCTION",
        "CHAPTER II – LITERATURE SURVEY": "CHAPTER II – LITERATURE SURVEY",
        "CHAPTER III – METHODOLOGY": "CHAPTER III – METHODOLOGY",
        "CHAPTER IV – RESULTS AND DISCUSSION": "CHAPTER IV – RESULTS AND DISCUSSION",
        "CHAPTER V – CONCLUSION AND FUTURE SCOPE": "CHAPTER V – CONCLUSION AND FUTURE SCOPE",
        "REFERENCES": "REFERENCES",
        "APPENDICES": "APPENDICES",
    }

    for row in toc_tbl.rows[1:]:
        sr = row.cells[0].text.strip()
        title = row.cells[1].text.strip()
        matched_page = None
        if title in toc_lookup and toc_lookup[title] in heading_pages:
            matched_page = heading_pages[toc_lookup[title]]
        elif sr.startswith("Appendix"):
            key = f"{sr}: {title}"
            for k, v in heading_pages.items():
                if k.startswith(sr):
                    matched_page = v
                    break
        elif sr and not sr.endswith("."):
            for k, v in heading_pages.items():
                if k.startswith(sr + " "):
                    matched_page = v
                    break
        if matched_page:
            p = row.cells[2].paragraphs[0]
            p.text = ""
            r = p.add_run(matched_page)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
            if sr.endswith("."):
                r.font.bold = True

    for row in lof_tbl.rows[1:]:
        fnum = row.cells[0].text.strip()
        if fnum in fig_pages:
            p = row.cells[2].paragraphs[0]
            p.text = ""
            r = p.add_run(fig_pages[fnum])
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)

    for row in lot_tbl.rows[1:]:
        tnum = row.cells[0].text.strip()
        if tnum in tbl_pages:
            p = row.cells[2].paragraphs[0]
            p.text = ""
            r = p.add_run(tbl_pages[tnum])
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)

    doc.save(docx_path)
    print(f"Updated TOC, LOF, and LOT page numbers in: {docx_path}")

    # Export final PDF via Word
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        wdoc = word.Documents.Open(os.path.abspath(docx_path))
        wdoc.Repaginate()
        for sec in wdoc.Sections:
            for hf in sec.Footers:
                hf.Range.Fields.Update()
        wdoc.Fields.Update()
        wdoc.Save()
        wdoc.ExportAsFixedFormat(
            OutputFileName=os.path.abspath(pdf_path),
            ExportFormat=17,  # wdExportFormatPDF
            OpenAfterExport=False,
            OptimizeFor=0,
            CreateBookmarks=1,  # wdExportCreateHeadingBookmarks
        )
        total_pages = wdoc.ComputeStatistics(2)  # wdStatisticPages = 2
        print(f"Successfully exported PDF ({total_pages} pages) to: {pdf_path}")
        wdoc.Close(SaveChanges=True)
    finally:
        word.Quit()


if __name__ == "__main__":
    generate_report()
    sync_exact_page_numbers_and_export_pdf(OUTPUT_DOCX, OUTPUT_PDF)
    print("COMPLETE! Both final report.docx and final report.pdf are ready.")
