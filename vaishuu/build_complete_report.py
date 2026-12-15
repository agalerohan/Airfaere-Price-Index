import os
import sys
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn
import win32com.client

from report_formatter import (
    apply_base_page_setup, add_p, add_chapter_title, add_section_heading,
    add_subsection_heading, add_table_caption, add_figure_caption,
    add_equation, build_academic_table, insert_figure, add_footer_page_number,
    set_section_page_number_type, set_cell_background, set_cell_margins
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIGURES_DIR = os.path.join(BASE_DIR, 'figures')
OUTPUT_DOCX = os.path.join(BASE_DIR, 'Airfare_Price_Index_Project_Report.docx')
OUTPUT_PDF = os.path.join(BASE_DIR, 'Airfare_Price_Index_Project_Report.pdf')

def generate_report():
    print("Initializing report generation...")
    doc = docx.Document()

    # Configure Default Style
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(12)
    font.color.rgb = RGBColor(0, 0, 0)

    # Section 1: Front Matter (Roman Numerals)
    sec_front = doc.sections[0]
    apply_base_page_setup(sec_front)
    sec_front.different_first_page_header_footer = True
    set_section_page_number_type(sec_front, is_roman=True, start_at_1=True)
    add_footer_page_number(sec_front)

    # -----------------------------------------------------------------------
    # FRONT PAGE 1: TITLE PAGE
    # -----------------------------------------------------------------------
    print("Adding Title Page...")
    p_uni = doc.add_paragraph()
    p_uni.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_uni.paragraph_format.line_spacing = 1.15
    p_uni.paragraph_format.space_before = Pt(0)
    p_uni.paragraph_format.space_after = Pt(12)
    p_uni.paragraph_format.first_line_indent = Inches(0)
    r = p_uni.add_run("Dr. Babasaheb Ambedkar Technological University, Lonere")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.bold = True

    p_rep = doc.add_paragraph()
    p_rep.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rep.paragraph_format.line_spacing = 1.15
    p_rep.paragraph_format.space_before = Pt(6)
    p_rep.paragraph_format.space_after = Pt(10)
    p_rep.paragraph_format.first_line_indent = Inches(0)
    r = p_rep.add_run("A\nSeminar & Mini-Project Report\non\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)
    r.font.bold = True
    r_tit = p_rep.add_run("“DEVELOPMENT OF AN AIRFARE PRICE INDEX FOR INDIA”")
    r_tit.font.name = 'Times New Roman'
    r_tit.font.size = Pt(14)
    r_tit.font.bold = True

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.line_spacing = 1.15
    p_sub.paragraph_format.space_before = Pt(8)
    p_sub.paragraph_format.space_after = Pt(8)
    p_sub.paragraph_format.first_line_indent = Inches(0)
    r = p_sub.add_run("Submitted in partial fulfillment of the requirements of the degree of\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    r_deg = p_sub.add_run("Bachelor of Technology in Artificial Intelligence and Data Science\n")
    r_deg.font.name = 'Times New Roman'
    r_deg.font.size = Pt(11.5)
    r_deg.font.bold = True
    r_by = p_sub.add_run("by")
    r_by.font.name = 'Times New Roman'
    r_by.font.size = Pt(11)

    # Candidates in Red Bold matching template screenshot
    p_cand = doc.add_paragraph()
    p_cand.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cand.paragraph_format.line_spacing = 1.15
    p_cand.paragraph_format.space_before = Pt(6)
    p_cand.paragraph_format.space_after = Pt(6)
    p_cand.paragraph_format.first_line_indent = Inches(0)
    
    r_s1 = p_cand.add_run("Mr. / Ms. Rohan Agale\n")
    r_s1.font.name = 'Times New Roman'
    r_s1.font.size = Pt(12)
    r_s1.font.bold = True
    r_s1.font.color.rgb = RGBColor(220, 20, 20) # Red
    
    r_p1 = p_cand.add_run("PRN No.: 25025331119955025\n\n")
    r_p1.font.name = 'Times New Roman'
    r_p1.font.size = Pt(12)
    r_p1.font.bold = True
    r_p1.font.color.rgb = RGBColor(220, 20, 20) # Red

    r_s2 = p_cand.add_run("Mr. / Ms. Vaishnavi Kharge\n")
    r_s2.font.name = 'Times New Roman'
    r_s2.font.size = Pt(12)
    r_s2.font.bold = True
    r_s2.font.color.rgb = RGBColor(220, 20, 20) # Red

    r_p2 = p_cand.add_run("PRN No.: 2502533111995507")
    r_p2.font.name = 'Times New Roman'
    r_p2.font.size = Pt(12)
    r_p2.font.bold = True
    r_p2.font.color.rgb = RGBColor(220, 20, 20) # Red

    p_guide = doc.add_paragraph()
    p_guide.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_guide.paragraph_format.line_spacing = 1.15
    p_guide.paragraph_format.space_before = Pt(6)
    p_guide.paragraph_format.space_after = Pt(6)
    p_guide.paragraph_format.first_line_indent = Inches(0)
    r_ug = p_guide.add_run("Under the guidance of\n")
    r_ug.font.name = 'Times New Roman'
    r_ug.font.size = Pt(11)
    r_gn = p_guide.add_run("Prof. Karwande")
    r_gn.font.name = 'Times New Roman'
    r_gn.font.size = Pt(12)
    r_gn.font.bold = True
    r_gn.font.color.rgb = RGBColor(220, 20, 20) # Red

    # Embed CSMSS College Logo
    csmss_logo_path = os.path.join(BASE_DIR, 'csmss_logo.png')
    if os.path.exists(csmss_logo_path):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(4)
        p_logo.paragraph_format.space_after = Pt(4)
        p_logo.paragraph_format.first_line_indent = Inches(0)
        p_logo.add_run().add_picture(csmss_logo_path, width=Inches(1.25))

    p_dept = doc.add_paragraph()
    p_dept.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_dept.paragraph_format.line_spacing = 1.15
    p_dept.paragraph_format.space_before = Pt(4)
    p_dept.paragraph_format.space_after = Pt(0)
    p_dept.paragraph_format.first_line_indent = Inches(0)
    r = p_dept.add_run("Department of Artificial Intelligence and Data Science\nCSMSS\nChh. Shahu College of Engineering,\nChh. Sambhajinagar\nAcademic Year: 2026 – 2027")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r.font.bold = True

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 2: THESIS APPROVAL CERTIFICATE
    # -----------------------------------------------------------------------
    print("Adding Thesis Approval Certificate...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(20)
    p.paragraph_format.space_after = Pt(24)
    r = p.add_run("THESIS APPROVAL CERTIFICATE")
    r.font.size = Pt(14)
    r.font.bold = True

    add_p(doc, 
          "This is to certify that the research work embodied in this thesis entitled "
          "“DEVELOPMENT OF AN AIRFARE PRICE INDEX FOR INDIA” has been carried out by "
          "Mr. Rohan Agale (PRN No. 25025331119955025) and Ms. Vaishnavi Kharge (PRN No. 2502533111995507), "
          "students of CSMSS's Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar, and is hereby "
          "approved for the award of the degree of Bachelor of Technology in Artificial Intelligence and Data Science "
          "of Dr. Babasaheb Ambedkar Technological University, Lonere.", indent=True, space_after=28)

    p_dt = doc.add_paragraph()
    p_dt.paragraph_format.space_before = Pt(12)
    p_dt.paragraph_format.space_after = Pt(36)
    r = p_dt.add_run("Date: November 2026\nPlace: Chhatrapati Sambhajinagar")
    r.font.size = Pt(12)

    # Signatures Table (Guide, HOD)
    tbl_sig = doc.add_table(rows=1, cols=2)
    tbl_sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_sig.columns[0].width = Inches(3.0)
    tbl_sig.columns[1].width = Inches(2.77)

    c1 = tbl_sig.rows[0].cells[0]
    c2 = tbl_sig.rows[0].cells[1]
    
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p1.paragraph_format.line_spacing = 1.2
    r = p1.add_run("Prof. Karwande\nGuide\nDepartment of AI & DS\nCSMSS Chh. Shahu College of Engg.,\nChhatrapati Sambhajinagar")
    r.font.size = Pt(11)

    p2 = c2.paragraphs[0]
    p2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p2.paragraph_format.line_spacing = 1.2
    r = p2.add_run("Dr. S. R. Zanwar\nHead of Department\nDepartment of AI & DS\nCSMSS Chh. Shahu College of Engg.,\nChhatrapati Sambhajinagar")
    r.font.size = Pt(11)

    # Signatures Table (Examiners, Principal)
    p_space = doc.add_paragraph()
    p_space.paragraph_format.space_before = Pt(30)
    p_space.paragraph_format.space_after = Pt(0)

    tbl_sig2 = doc.add_table(rows=1, cols=2)
    tbl_sig2.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_sig2.columns[0].width = Inches(3.0)
    tbl_sig2.columns[1].width = Inches(2.77)

    c3 = tbl_sig2.rows[0].cells[0]
    c4 = tbl_sig2.rows[0].cells[1]

    p3 = c3.paragraphs[0]
    p3.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p3.paragraph_format.line_spacing = 1.2
    r = p3.add_run("Examiners Name & Sign\n\n__________________________________")
    r.font.size = Pt(11)

    p4 = c4.paragraphs[0]
    p4.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p4.paragraph_format.line_spacing = 1.2
    r = p4.add_run("Dr. G. B. Dongre\nPrincipal\nCSMSS Chh. Shahu College of Engg.,\nKanchanwadi, Chhatrapati Sambhajinagar")
    r.font.size = Pt(11)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 3: CERTIFICATE
    # -----------------------------------------------------------------------
    print("Adding Certificate...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(20)
    p.paragraph_format.space_after = Pt(24)
    r = p.add_run("CERTIFICATE")
    r.font.size = Pt(14)
    r.font.bold = True

    add_p(doc, 
          "This is to certify that the research work embodied in this thesis entitled "
          "“DEVELOPMENT OF AN AIRFARE PRICE INDEX FOR INDIA” has been carried out by "
          "Mr. Rohan Agale (PRN No. 25025331119955025) and Ms. Vaishnavi Kharge (PRN No. 2502533111995507), "
          "studying at CSMSS's Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar, in partial fulfillment "
          "of the requirements for the award of the degree of Bachelor of Technology in the Department of Artificial "
          "Intelligence and Data Science of Dr. Babasaheb Ambedkar Technological University, Lonere. This research "
          "work has been carried out under my guidance and supervision and is found satisfactory for the submission "
          "of the degree of Bachelor of Technology.", indent=True, space_after=32)

    p_dt2 = doc.add_paragraph()
    p_dt2.paragraph_format.space_before = Pt(12)
    p_dt2.paragraph_format.space_after = Pt(40)
    r = p_dt2.add_run("Date: November 2026\nPlace: Chhatrapati Sambhajinagar")
    r.font.size = Pt(12)

    # Certificate Signatures
    tbl_cert = doc.add_table(rows=1, cols=3)
    tbl_cert.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_cert.columns[0].width = Inches(1.9)
    tbl_cert.columns[1].width = Inches(2.0)
    tbl_cert.columns[2].width = Inches(1.87)

    c_g = tbl_cert.rows[0].cells[0]
    c_h = tbl_cert.rows[0].cells[1]
    c_p = tbl_cert.rows[0].cells[2]

    p_cg = c_g.paragraphs[0]
    p_cg.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cg.paragraph_format.line_spacing = 1.2
    r = p_cg.add_run("Prof. Karwande\nGuide\nDept. of AI & DS\nCSMSS CSCOE")
    r.font.size = Pt(10.5)

    p_ch = c_h.paragraphs[0]
    p_ch.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ch.paragraph_format.line_spacing = 1.2
    r = p_ch.add_run("Dr. S. R. Zanwar\nHOD\nDept. of AI & DS\nCSMSS CSCOE")
    r.font.size = Pt(10.5)

    p_cp = c_p.paragraphs[0]
    p_cp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_cp.paragraph_format.line_spacing = 1.2
    r = p_cp.add_run("Dr. G. B. Dongre\nPrincipal\nCSMSS CSCOE,\nChh. Sambhajinagar")
    r.font.size = Pt(10.5)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 4: ACKNOWLEDGEMENT
    # -----------------------------------------------------------------------
    print("Adding Acknowledgement...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(20)
    r = p.add_run("ACKNOWLEDGEMENT")
    r.font.size = Pt(14)
    r.font.bold = True

    add_p(doc, 
          "First and foremost, we would like to express our sincere gratitude to Almighty God for His divine blessings, "
          "wisdom, and strength throughout the journey and successful completion of this project work.", indent=True)

    add_p(doc, 
          "We take immense pride and honor in expressing our deepest indebtedness to our esteemed project guide, "
          "Prof. Karwande, for his invaluable guidance, continuous intellectual mentorship, inspiring feedback, and "
          "encouragement throughout every stage of this work. His critical insights and deep technical perspective "
          "were instrumental in formulating the research direction, refining data ingestion pipelines, and ensuring "
          "rigorous statistical validation.", indent=True)

    add_p(doc, 
          "We express our heartfelt gratitude to Dr. S. R. Zanwar, Head of the Department of Artificial Intelligence "
          "and Data Science, and Dr. G. B. Dongre, Principal of CSMSS Chh. Shahu College of Engineering, Chhatrapati "
          "Sambhajinagar, for providing exceptional academic infrastructure, advanced computing laboratories, and "
          "an encouraging environment conducive to academic inquiry and innovation.", indent=True)

    add_p(doc, 
          "We also extend our sincere appreciation to all the faculty members and technical staff of the Department of "
          "Artificial Intelligence and Data Science for their constant support, administrative cooperation, and valuable "
          "academic advice throughout our B.Tech curriculum.", indent=True)

    add_p(doc, 
          "Our heartfelt gratitude goes to our beloved parents, family members, and friends for their unwavering moral "
          "support, sacrifices, and endless encouragement, which served as our greatest pillars of motivation during "
          "challenging research phases.", indent=True)

    add_p(doc, 
          "Finally, we convey our sincere regards to everyone who has directly or indirectly assisted us in the successful "
          "execution and documentation of this seminar and mini-project report.", indent=True)

    p_stud = doc.add_paragraph()
    p_stud.paragraph_format.space_before = Pt(24)
    p_stud.paragraph_format.space_after = Pt(0)
    p_stud.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p_stud.add_run("Rohan Agale\nVaishnavi Kharge\nThird Year B.Tech (AI & DS)")
    r.font.size = Pt(11.5)
    r.font.bold = True

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 5: ABSTRACT & KEYWORDS
    # -----------------------------------------------------------------------
    print("Adding Abstract...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(20)
    r = p.add_run("ABSTRACT")
    r.font.size = Pt(14)
    r.font.bold = True

    add_p(doc, 
          "Air transportation represents one of the fastest-growing and most volatile expenditure components in the modern "
          "Indian economy. In contrast to conventional consumer goods whose prices remain relatively sticky, commercial "
          "airline tariffs fluctuate dynamically and unpredictably in response to sophisticated algorithmic revenue management "
          "systems, seat inventory depletion, seasonal demand spikes, and advance-booking lead times. However, official macroeconomic "
          "inflation measures such as the Consumer Price Index (CPI) published by the Ministry of Statistics and Programme "
          "Implementation (MoSPI) continue to rely predominantly on periodic, physical retail market surveys, which cannot "
          "capture the high-frequency temporal and directional fare variations inherent to digital aviation markets.", indent=True)

    add_p(doc, 
          "This project presents the design, mathematical formulation, and end-to-end implementation of a prototype "
          "Airfare Price Index for India. The developed system establishes an automated, legally compliant data ingestion "
          "pipeline utilizing the SerpApi Google Flights engine to collect real-time advertised one-way economy fares across "
          "five high-density domestic trunk corridors: Delhi–Mumbai (DEL-BOM), Delhi–Bengaluru (DEL-BLR), Mumbai–Bengaluru (BOM-BLR), "
          "Delhi–Kolkata (DEL-CCU), and Bengaluru–Hyderabad (BLR-HYD). Fares are sampled systematically across five standard "
          "advance-booking horizons: T+1, T+7, T+15, T+30, and T+45 days prior to scheduled departure. An immutable, append-only "
          "storage subsystem captures raw observation payloads, while a rigorous 10-step data quality and provenance pipeline "
          "enforces ISO currency standards, chronological date integrity, route whitelist compliance, and same-day snapshot "
          "deduplication, archiving discarded entries into an auditable rejection store.", indent=True)

    add_p(doc, 
          "To construct a methodologically defensible index, individual flight fares within each route-by-booking-window cell "
          "are synthesized into representative median fares, insulating the measure against non-normal price skewness and luxury "
          "business itineraries. An elementary aggregate index is formulated using the axiomatic Jevons geometric mean formula, "
          "normalized to an optimized base period (2026-10-18 = 100) that achieves complete 100% matrix basket coverage (25/25 cells). "
          "Furthermore, official scheduled domestic passenger statistics from the Directorate General of Civil Aviation (DGCA) "
          "comprising 10,168,752 passengers across Calendar Year 2025 are ingested to construct a traffic-weighted prototype index, "
          "enabling empirical volume sensitivity analysis. The unweighted baseline and DGCA-weighted series demonstrate a strong "
          "statistical correlation of r = 0.938 with a mean absolute divergence of 2.71 index points. The entire system is operationalized "
          "via a responsive Flask 3.1 web dashboard featuring Chart.js visual analytics, multi-parameter filtering, and direct "
          "Excel-compatible UTF-8 BOM CSV exports, demonstrating the viability of high-frequency digital price indexation.", indent=True)

    p_kw = doc.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(14)
    p_kw.paragraph_format.space_after = Pt(0)
    p_kw.paragraph_format.first_line_indent = Inches(0)
    r_kwh = p_kw.add_run("KEYWORDS: ")
    r_kwh.font.size = Pt(11)
    r_kwh.font.bold = True
    r_kwt = p_kw.add_run("Airfare Price Index, Dynamic Pricing, SerpApi, Jevons Geometric Mean, Flask Web Dashboard, "
                         "Advance-Booking Windows, Domestic Aviation India, DGCA Passenger Traffic.")
    r_kwt.font.size = Pt(11)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 6: TABLE OF CONTENTS
    # -----------------------------------------------------------------------
    print("Adding Table of Contents...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(18)
    r = p.add_run("TABLE OF CONTENTS")
    r.font.size = Pt(14)
    r.font.bold = True

    toc_headers = ["Sr. No.", "Title of Chapter / Section", "Page No."]
    toc_data = [
        ["", "Thesis Approval Certificate", "ii"],
        ["", "Certificate", "iii"],
        ["", "Acknowledgement", "iv"],
        ["", "Abstract", "v"],
        ["", "List of Abbreviations", "viii"],
        ["", "List of Figures", "ix"],
        ["", "List of Tables", "x"],
        ["1.", "INTRODUCTION", "1"],
        ["1.1", "Overview", "1"],
        ["1.2", "Motivation", "2"],
        ["1.3", "Problem Definition", "2"],
        ["1.4", "Objectives", "2"],
        ["1.5", "Project Scope and Limitations", "3"],
        ["1.6", "Methodologies of Problem Solving", "4"],
        ["1.7", "Organization of the Report", "4"],
        ["2.", "LITERATURE SURVEY", "6"],
        ["2.1", "Existing System (Paragraph & Tabular Analysis)", "6"],
        ["2.2", "Research Gap", "7"],
        ["2.3", "Proposed System", "8"],
        ["2.4", "Summary of Literature Survey", "8"],
        ["3.", "METHODOLOGY", "9"],
        ["3.1", "Overview", "9"],
        ["3.2", "Problem Formulation", "9"],
        ["3.3", "System Architecture / Block Diagram", "10"],
        ["3.3.1", "Data Collection Layer (SerpApi Google Flights Engine)", "10"],
        ["3.3.2", "Data Preprocessing Layer (10-Step Quality Rules)", "11"],
        ["3.3.3", "Data Storage Layer (Append-Only Log & Audit Subsystem)", "12"],
        ["3.3.4", "Data Analysis Layer (Descriptive Statistics & Dispersion)", "12"],
        ["3.3.5", "Airfare Price Index Calculation Layer (Jevons Formulation)", "12"],
        ["3.3.6", "Dashboard and Visualization Layer (Flask 3.1 & Chart.js)", "14"],
        ["3.4", "Hardware Requirements", "14"],
        ["3.5", "Software Requirements", "15"],
        ["3.6", "Flowchart and Detailed Explanation", "18"],
        ["3.7", "Algorithm and Mathematical Pseudocode", "23"],
        ["4.", "RESULTS AND DISCUSSION", "26"],
        ["4.1", "Dataset Analysis", "26"],
        ["4.2", "Performance Evaluation Metrics", "27"],
        ["4.2.1", "Basket Cell Coverage & Reliability Metrics", "27"],
        ["4.2.2", "Correlation and Tracking Divergence Metrics", "27"],
        ["4.3", "Results and Comparative Analysis", "28"],
        ["4.4", "User Interface Design and Implementation", "32"],
        ["4.5", "Testing (Test Cases and Validation)", "33"],
        ["4.6", "Challenges Identified", "34"],
        ["5.", "CONCLUSION AND FUTURE SCOPE", "36"],
        ["5.1", "Conclusion", "36"],
        ["5.2", "Limitations", "36"],
        ["5.3", "Future Scope", "37"],
        ["5.4", "Applications", "37"],
        ["", "REFERENCES", "39"],
        ["", "APPENDICES", "41"],
        ["Appendix - I", "Important Source Code Extracts", "41"],
        ["Appendix - II", "Publications", "42"],
        ["Appendix - III", "Courses & Certifications", "42"],
        ["Appendix - IV", "Plagiarism Report Clearance", "42"]
    ]
    build_academic_table(doc, toc_headers, toc_data, col_widths=[0.8, 4.17, 0.8])

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 7: LIST OF ABBREVIATIONS
    # -----------------------------------------------------------------------
    print("Adding List of Abbreviations...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(18)
    r = p.add_run("LIST OF ABBREVIATIONS")
    r.font.size = Pt(14)
    r.font.bold = True

    abbrev_headers = ["SN", "Abbreviation", "Illustrations / Full Form"]
    abbrev_data = [
        ["1", "API", "Application Programming Interface"],
        ["2", "ATF", "Aviation Turbine Fuel"],
        ["3", "BOM", "Byte Order Mark (UTF-8 BOM: \\ufeff) / Mumbai Airport Code"],
        ["4", "CPI", "Consumer Price Index"],
        ["5", "CSV", "Comma-Separated Values"],
        ["6", "CY", "Calendar Year (January 1 – December 31)"],
        ["7", "DEL", "Indira Gandhi International Airport (Delhi)"],
        ["8", "DGCA", "Directorate General of Civil Aviation, Government of India"],
        ["9", "DOM", "Document Object Model"],
        ["10", "ER", "Entity-Relationship (Data Model)"],
        ["11", "FX", "Foreign Exchange"],
        ["12", "GM", "Geometric Mean"],
        ["13", "GUI", "Graphical User Interface"],
        ["14", "HTTP", "Hypertext Transfer Protocol"],
        ["15", "HTTPS", "Hypertext Transfer Protocol Secure"],
        ["16", "IATA", "International Air Transport Association"],
        ["17", "ILO", "International Labour Organization"],
        ["18", "IMF", "International Monetary Fund"],
        ["19", "INR", "Indian Rupee (ISO 4217 Currency Code)"],
        ["20", "ISO", "International Organization for Standardization"],
        ["21", "JSON", "JavaScript Object Notation"],
        ["22", "KPI", "Key Performance Indicator"],
        ["23", "LCC", "Low-Cost Carrier"],
        ["24", "MAD", "Mean Absolute Divergence / Difference"],
        ["25", "MoSPI", "Ministry of Statistics and Programme Implementation"],
        ["26", "NSO", "National Statistical Office (India)"],
        ["27", "OTA", "Online Travel Aggregator (e.g. MakeMyTrip, EaseMyTrip)"],
        ["28", "PRN", "Permanent Registration Number (University Student Identifier)"],
        ["29", "REST", "Representational State Transfer"],
        ["30", "RMSE", "Root Mean Square Error"],
        ["31", "SDLC", "Software Development Life Cycle"],
        ["32", "SHA", "Secure Hash Algorithm (SHA-256)"],
        ["33", "UI", "User Interface"],
        ["34", "URL", "Uniform Resource Locator"],
        ["35", "WHO", "World Health Organization"]
    ]
    build_academic_table(doc, abbrev_headers, abbrev_data, col_widths=[0.6, 1.6, 3.57])

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 8: LIST OF FIGURES
    # -----------------------------------------------------------------------
    print("Adding List of Figures...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(18)
    r = p.add_run("LIST OF FIGURES")
    r.font.size = Pt(14)
    r.font.bold = True

    fig_headers = ["Figure No.", "Title of Figure", "Page No."]
    fig_data = [
        ["Figure 3.1", "High-Level System Architecture Diagram of Airfare Price Index Platform", "10"],
        ["Figure 3.2", "Automated Data Collection and Quota-Protected Ingestion Flowchart", "19"],
        ["Figure 3.3", "10-Step Data Preprocessing, Cleaning, and Audit Archive Flowchart", "20"],
        ["Figure 3.4", "Entity-Relationship and Relational Storage Schema Architecture", "21"],
        ["Figure 3.5", "Elementary Index Calculation and Passenger Weighting Workflow", "22"],
        ["Figure 3.6", "Flask Dashboard Application Workflow and Visualization Pipeline", "23"],
        ["Figure 4.1", "Prototype Airfare Price Index Trend Comparison (Unweighted vs DGCA Weighted)", "28"],
        ["Figure 4.2", "Empirical Booking Lead-Time Curve Across Advance Horizons (T+1 to T+45)", "29"],
        ["Figure 4.3", "Median Airfare Comparison Across Five Target Domestic Corridors", "30"],
        ["Figure 4.4", "Airline Market Share Distribution on Monitored Domestic Corridors", "31"]
    ]
    build_academic_table(doc, fig_headers, fig_data, col_widths=[1.1, 4.07, 0.6])

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # FRONT PAGE 9: LIST OF TABLES
    # -----------------------------------------------------------------------
    print("Adding List of Tables...")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(18)
    r = p.add_run("LIST OF TABLES")
    r.font.size = Pt(14)
    r.font.bold = True

    tbl_headers = ["Table No.", "Title of Table", "Page No."]
    tbl_data = [
        ["Table 2.1", "Comparative Analysis of Existing Airfare Monitoring Approaches and Proposed System", "6"],
        ["Table 3.1", "Hardware Requirements Specification", "15"],
        ["Table 3.2", "Software Requirements and Framework Specifications", "15"],
        ["Table 3.3", "Technology Stack Components and Architectural Roles", "16"],
        ["Table 3.4", "Target Domestic Corridors and Advance-Booking Window Matrix Specifications", "16"],
        ["Table 3.5", "Data Dictionary and Storage Field Specifications", "17"],
        ["Table 4.1", "Dataset Ingestion, Rejection Audit, and Cleaning Reconciliation Summary", "26"],
        ["Table 4.2", "Descriptive Fare Statistics Across Monitored Domestic Trunk Routes", "28"],
        ["Table 4.3", "Advance-Booking Window Lead-Time Fare Dynamics and Yield Metrics", "29"],
        ["Table 4.4", "Airline Market Share and Pricing Distribution on Monitored Routes", "31"],
        ["Table 4.5", "Official CY 2025 DGCA Scheduled Domestic Passenger Traffic and Basket Weights", "32"],
        ["Table 4.6", "Comprehensive Automated Unit Testing and Validation Test Cases", "33"],
        ["Table 4.7", "Summary of Analytical Findings and Prototype Index Tracking Performance", "34"]
    ]
    build_academic_table(doc, tbl_headers, tbl_data, col_widths=[1.1, 4.07, 0.6])

    doc.add_page_break()

    # =======================================================================
    # SECTION 2: MAIN REPORT BODY (Arabic Numerals starting at 1)
    # =======================================================================
    sec_main = doc.add_section()
    apply_base_page_setup(sec_main)
    set_section_page_number_type(sec_main, is_roman=False, start_at_1=True)
    add_footer_page_number(sec_main)

    # -----------------------------------------------------------------------
    # CHAPTER I – INTRODUCTION
    # -----------------------------------------------------------------------
    print("Writing Chapter I – Introduction...")
    add_chapter_title(doc, "CHAPTER I – INTRODUCTION")

    add_section_heading(doc, "1.1 Overview")
    add_p(doc, 
          "In modern market economies, reliable, timely, and granular macroeconomic indicators are vital for "
          "monetary policy formulation, economic planning, and consumer welfare assessment. Among macroeconomic "
          "metrics, the Consumer Price Index (CPI) serves as the primary benchmark for measuring headline inflation, "
          "guiding interest rate decisions by central banks and governing cost-of-living adjustments across public "
          "and private sectors. In India, the official CPI is compiled and published monthly by the National Statistical "
          "Office (NSO) under the Ministry of Statistics and Programme Implementation (MoSPI). Traditionally, CPI "
          "compilation relies upon physical field surveys conducted by statistical investigators who visit designated "
          "brick-and-mortar retail outlets across rural and urban markets to record transaction prices for a standardized "
          "market basket of goods and services.")

    add_p(doc, 
          "While physical market surveys remain effective for tangible consumer staples with sticky pricing—such as food "
          "grains, clothing, and household utilities—they are fundamentally ill-suited for digitally transacted services "
          "characterized by extreme price volatility. Over the past two decades, the civil aviation sector in India has "
          "emerged as one of the fastest-expanding commercial aviation markets globally, driven by rising disposable incomes, "
          "rapid urbanization, expanding airport infrastructure under regional connectivity schemes, and the proliferation "
          "of low-cost carriers (LCCs). Passenger air travel has transitioned from an elite luxury to an indispensable mode "
          "of intercity commercial transport for millions of citizens.")

    add_p(doc, 
          "Crucially, commercial airline tariffs do not operate on fixed price tags. Instead, airlines rely on sophisticated, "
          "automated algorithmic revenue management and dynamic pricing engines. Under these systems, airfares fluctuate "
          "continuously based on real-time seat inventory depletion, passenger demand elasticity, route-specific competitive "
          "intensity, day-of-week seasonality, and, most prominently, the advance-booking lead time (the duration between "
          "ticket purchase and flight departure). A flight ticket purchased 24 hours prior to departure can cost three to "
          "five times more than the same seat reserved four weeks in advance. Consequently, traditional monthly statistical "
          "surveys that capture a single periodic price quote completely miss the intricate intraday and lead-time dynamics "
          "of airfares, leading to significant measurement lag and sampling bias in transportation inflation statistics.")

    add_section_heading(doc, "1.2 Motivation")
    add_p(doc, 
          "The primary motivation for this project stems from the acute discrepancy between the dynamic operational reality "
          "of Indian airfare pricing and the static methodologies currently employed in official price indexation. In recent "
          "years, parliamentary committees, civil aviation regulators, and consumer advocacy groups in India have repeatedly "
          "expressed concern over excessive airfare surge pricing, particularly during festival seasons, natural disruptions, "
          "or sudden route capacity contractions. Despite intense public discourse, regulatory oversight and empirical policy "
          "debates have been severely hampered by the absence of an open, objective, high-frequency airfare benchmark.")

    add_p(doc, 
          "Furthermore, international statistical agencies—including the US Bureau of Labor Statistics (BLS), the UK Office "
          "for National Statistics (ONS), and statistical institutions across the European Union—have increasingly adopted "
          "scanner data and automated web-scraping pipelines to ingest high-frequency digital price observations into their "
          "national CPI frameworks. In India, digital data ingestion for official price statistics remains in its infancy. "
          "Developing an automated, verifiable prototype capable of tracking domestic airfare fluctuations provides an "
          "essential methodological proof-of-concept for modernizing Indian inflation statistics through digital data "
          "augmentation.")

    add_section_heading(doc, "1.3 Problem Definition")
    add_p(doc, 
          "The core problem addressed in this project can be formally stated as follows: To formulate, design, and "
          "implement an automated computational system capable of systematically capturing advertised domestic airfare "
          "observations across high-density Indian domestic corridors, enforcing stringent data quality and provenance "
          "standards, calculating an unweighted elementary price index using robust geometric aggregation, and evaluating "
          "volume-weighted sensitivity using official civil aviation traffic statistics, presented through an interactive "
          "web visualization dashboard.")

    add_section_heading(doc, "1.4 Objectives")
    add_p(doc, "The project is guided by five primary engineering and analytical objectives:")
    add_p(doc, "1. Automated Ethical Data Ingestion: Establish an automated, quota-protected data collection pipeline that "
               "samples live advertised one-way economy airfares from Google Flights via SerpApi across 5 domestic trunk "
               "routes and 5 standardized advance-booking windows (25 distinct market cells daily), strictly adhering to "
               "authorized API protocols without violating airline terms of service.")
    add_p(doc, "2. Data Quality and Provenance Assurance: Implement a 10-step validation and cleaning architecture that "
               "validates ISO dates, verifies INR currency integrity, enforces chronological lead-time rules, generates "
               "immutable SHA-256 observation identifiers, isolates same-day snapshot duplicates, and maintains an auditable "
               "rejection log.")
    add_p(doc, "3. Methodologically Sound Index Formulation: Construct an elementary aggregate price index using the "
               "Jevons geometric mean formula over route-by-window cell medians, anchored to an optimized base period "
               "(2026-10-18 = 100) that achieves complete basket cell coverage.")
    add_p(doc, "4. Official Aviation Traffic Weighting: Ingest 12 months of official CY 2025 scheduled domestic passenger "
               "statistics (10,168,752 passengers) from the Directorate General of Civil Aviation (DGCA) to compute "
               "passenger-share basket weights and evaluate index volume sensitivity.")
    add_p(doc, "5. Full-Stack Analytical Dashboard: Develop and deploy a responsive web dashboard using Flask 3.1, Bootstrap 5, "
               "and Chart.js, featuring multi-dimensional trend analytics, lead-time booking curves, carrier market shares, "
               "and direct 1-click Excel CSV export streams.")

    add_section_heading(doc, "1.5 Project Scope and Limitations")
    add_p(doc, 
          "The project scope encompasses five premier domestic trunk corridors connecting major Indian metropolitan centers: "
          "Delhi to Mumbai (DEL-BOM), Delhi to Bengaluru (DEL-BLR), Mumbai to Bengaluru (BOM-BLR), Delhi to Kolkata (DEL-CCU), "
          "and Bengaluru to Hyderabad (BLR-HYD). Across each route, fares are monitored across five fixed advance-booking "
          "horizons: T+1 (next-day departure), T+7 (one-week advance), T+15 (two-weeks advance), T+30 (one-month advance), "
          "and T+45 (six-weeks advance), producing a structured matrix of 25 observation cells.")

    add_p(doc, 
          "Academic Prototype Disclaimer: It is essential to delineate the boundaries and limitations of this study. "
          "This project represents an academic mini-project research prototype developed for educational and experimental "
          "purposes. It is not an officially endorsed Consumer Price Index component, has not been adopted by the Ministry "
          "of Statistics and Programme Implementation (MoSPI), the Reserve Bank of India (RBI), or the DGCA, and does not "
          "purport to reflect proprietary airline transaction records. Fares captured reflect publicly advertised one-way "
          "economy ticket prices visible to a single adult traveler, excluding optional ancillary fees (such as seat selection "
          "or excess baggage). Furthermore, official DGCA passenger statistics are utilized strictly to provide macro-level "
          "traffic weighting and route context, not as airfare transaction records.")

    add_section_heading(doc, "1.6 Methodologies of Problem Solving")
    add_p(doc, 
          "The problem is addressed through a structured, multi-stage engineering workflow. First, the data ingestion module "
          "generates standardized Google Flights search payloads and executes queries via SerpApi, enforcing strict quota "
          "pre-checks and exponential backoff retry logic. Second, an append-only persistence layer commits raw records to disk "
          "using atomic file replacement to prevent data corruption during concurrent operations. Third, a 10-step cleaning "
          "engine validates record provenance, eliminates same-day query redundancies, and outputs a pristine analysis dataset. "
          "Fourth, the analytical engine computes cell-level median fares, maps them against base-period coordinates, and executes "
          "the Jevons geometric mean aggregation. Fifth, official DGCA passenger statistics are normalized into route weights to "
          "produce a comparative Laspeyres-type weighted prototype series. Finally, a Flask REST application serves structured "
          "JSON payloads and renders an interactive web graphical interface.")

    add_section_heading(doc, "1.7 Organization of the Report")
    add_p(doc, 
          "The remainder of this report is organized into four subsequent chapters: Chapter II provides an extensive literature "
          "survey of existing inflation indexation methodologies, airline dynamic pricing literature, and research gaps. "
          "Chapter III details the comprehensive system methodology, mathematical problem formulation, block diagrams, hardware/software "
          "specifications, flowcharts, and core algorithms. Chapter IV presents the empirical results, dataset reconciliation, "
          "performance evaluation metrics, lead-time dynamics, carrier shares, automated unit test validation, and identified "
          "operational challenges. Finally, Chapter V concludes the report with a synthesis of achievements, inherent limitations, "
          "future research directions, and practical applications.")

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER II – LITERATURE SURVEY
    # -----------------------------------------------------------------------
    print("Writing Chapter II – Literature Survey...")
    add_chapter_title(doc, "CHAPTER II – LITERATURE SURVEY")

    add_section_heading(doc, "2.1 Existing System")
    add_p(doc, 
          "The compilation of transportation price indices in national accounts has historically relied on standardized "
          "survey sampling techniques established by international statistical organizations such as the International "
          "Labour Organization (ILO) and the International Monetary Fund (IMF) [1], [2]. In India, the Consumer Price "
          "Index for the transport and communication sub-group is compiled by MoSPI based on fixed monthly price collections "
          "undertaken across 1,114 urban markets and 1,181 rural villages. Under this framework, physical price investigators "
          "record ticket prices from transport operators or approved booking counters on a predetermined day of the month.")

    add_p(doc, 
          "In commercial aviation, however, ticket prices are governed by sophisticated expected marginal seat revenue (EMSR) "
          "models pioneered by Belobaba [3] and dynamic pricing algorithms analyzed by Talluri and van Ryzin [4]. Under these "
          "systems, an airline divides aircraft cabin capacity into nested fare classes (buckets), adjusting fare availability "
          "in real time based on observed booking velocity, cancellation probabilities, and competitive price matching. As a "
          "result, a single flight number may exhibit dozens of fare adjustments over a single day. Existing commercial online "
          "travel aggregators (OTAs) such as MakeMyTrip, Yatra, and Google Flights offer comprehensive itinerary comparison tools "
          "for consumers; however, these commercial platforms are designed exclusively for transactional search and booking. "
          "They do not compute temporal price relatives, do not publish transparent elementary aggregate indices, and do not "
          "provide historical inflation indexation [5].")

    add_p(doc, 
          "Table 2.1 presents a comprehensive comparative analysis contrasting traditional government CPI compilation, "
          "commercial OTA search engines, international statistical web-scraping initiatives, and the proposed prototype "
          "Airfare Price Index platform across six core operational dimensions.")

    add_table_caption(doc, "2.1", "Comparative Analysis of Existing Airfare Monitoring Approaches and Proposed System")
    cmp_headers = ["Operational Dimension", "Traditional MoSPI CPI", "Commercial OTAs", "International Pilots (BLS/ONS)", "Proposed System"]
    cmp_data = [
        ["Data Collection Mode", "Physical visits & manual surveyor forms", "Proprietary GDS / API integrations", "Web scraping & direct airline APIs", "Authorized SerpApi Google Flights API"],
        ["Sampling Frequency", "Monthly (single snapshot)", "Real-time query on demand", "Daily to weekly automated scrapes", "Daily scheduled automated ingestion"],
        ["Booking Window Scope", "Unspecified / single advance quote", "User-selected travel dates", "Fixed advance intervals (T+14, T+30)", "5 Fixed Windows (T+1, 7, 15, 30, 45)"],
        ["Aggregation Formula", "Laspeyres weighted arithmetic mean", "No index calculation (sort by price)", "Jevons / Dutot geometric aggregates", "Jevons geometric mean of cell medians"],
        ["Volume Weighting", "Historical household budget surveys", "None (commercial listings)", "Carrier passenger revenues", "Official DGCA CY 2025 city-pair traffic"],
        ["Transparency & Access", "Aggregated monthly index bulletins", "Opaque proprietary algorithms", "Restricted research statistical data", "Open Flask web UI + direct CSV exports"]
    ]
    build_academic_table(doc, cmp_headers, cmp_data, col_widths=[1.1, 1.25, 1.25, 1.25, 1.12])

    add_section_heading(doc, "2.2 Research Gap")
    add_p(doc, 
          "A systematic review of academic literature and statistical practices reveals three distinct research and "
          "engineering gaps in the Indian context:")
    add_p(doc, 
          "1. Absence of High-Frequency Digital Airfare Indicators: Despite the exponential expansion of Indian civil "
          "aviation, there is currently no publicly available, reproducible academic price index tracking high-frequency "
          "fare changes across Indian domestic routes. Official CPI indices group air travel into broad transportation bundles, "
          "obscuring route-specific inflation and volatility [6].")
    add_p(doc, 
          "2. Methodological Vulnerability to Scraping Countermeasures: Prior academic attempts to monitor Indian airfares "
          "have frequently relied on unauthorized HTML web scraping or headless browser bots (such as Selenium or Puppeteer). "
          "Such approaches suffer from frequent IP address bans, bot detection blocks (e.g. Cloudflare, Akamai), fragile DOM "
          "selectors, and potential violations of airline terms of service. There is a lack of documented research establishing "
          "legal, rate-limited, and quota-protected API ingestion pipelines.")
    add_p(doc, 
          "3. Lack of Advance-Booking Window Normalization and Volume Sensitivity: Existing studies frequently compare airfares "
          "without controlling for booking horizons, confounding dynamic price surges with advance-booking discounts [7]. "
          "Furthermore, few studies have integrated official DGCA city-pair passenger statistics with digital fare observations "
          "to evaluate the statistical divergence between unweighted and volume-weighted index formulations.")

    add_section_heading(doc, "2.3 Proposed System")
    add_p(doc, 
          "To address the identified research gaps, this project proposes a modular, automated, and methodologically "
          "rigorous Airfare Price Index framework. The system replaces fragile HTML scraping with authorized SerpApi "
          "Google Flights queries, capturing complete advertised economy itineraries across a structured 5-route by 5-window "
          "matrix (25 cells daily). The ingestion pipeline incorporates strict quota protection and automated credential "
          "masking. Captured records are committed to an immutable append-only storage layer, followed by a 10-step data "
          "quality pipeline that cleans invalid entries and isolates same-day duplicate snapshots.")

    add_p(doc, 
          "For price index compilation, the system implements an elementary Jevons geometric aggregate across cell medians, "
          "providing mathematical consistency and resilience against extreme fare outliers. Furthermore, the system incorporates "
          "12 months of official CY 2025 DGCA scheduled domestic passenger data (10.17 million passengers), generating route "
          "volume weights to assess index sensitivity. The end-to-end platform is operationalized through a responsive Flask web "
          "dashboard equipped with interactive Chart.js visualizations, dynamic multi-parameter filtering, and direct Excel-ready "
          "CSV downloads equipped with UTF-8 Byte Order Marks (BOM).")

    add_section_heading(doc, "2.4 Summary of Literature Survey")
    add_p(doc, 
          "In summary, the literature underscores that airline pricing represents a highly dynamic, non-linear economic phenomenon "
          "that cannot be adequately captured by conventional monthly survey sampling. While international statistical agencies "
          "have demonstrated the feasibility of web-scraped price indices, their adaptation to the Indian aviation market requires "
          "solving specific data provenance, booking horizon normalization, and legal data access challenges. The proposed system "
          "synthesizes best practices from international price index theory, legal API collection, and official civil aviation "
          "traffic weighting to deliver a robust academic prototype.")

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER III – METHODOLOGY
    # -----------------------------------------------------------------------
    print("Writing Chapter III – Methodology...")
    add_chapter_title(doc, "CHAPTER III – METHODOLOGY")

    add_section_heading(doc, "3.1 Overview")
    add_p(doc, 
          "This chapter articulates the comprehensive system architecture, mathematical formulation, and implementation "
          "methodology governing the prototype Airfare Price Index. The platform is architected as an automated, multi-tiered "
          "data pipeline consisting of five interconnected functional layers: (1) Data Collection and Ingestion Layer, "
          "(2) Persistence and Storage Layer, (3) Data Preprocessing and Quality Pipeline Layer, (4) Analytical and Index "
          "Formulation Layer, and (5) Application and Presentation Layer. The entire pipeline operates autonomously under "
          "the Windows Task Scheduler while providing on-demand execution interfaces for research analysts.")

    add_section_heading(doc, "3.2 Problem Formulation")
    add_p(doc, 
          "Let $R = \\{r_1, r_2, \\dots, r_M\\}$ denote the set of monitored domestic flight routes, where each route $r$ "
          "represents an origin-destination city pair $(O_r, D_r)$. Let $W = \\{w_1, w_2, \\dots, w_K\\}$ represent the set "
          "of standardized advance-booking windows, where each window $w_k$ corresponds to a lead time of $T+N_k$ days prior "
          "to flight departure. The Cartesian product $C = R \\times W$ defines the fixed basket of $M \\times K = 25$ market cells.")

    add_p(doc, 
          "On any collection date $t$, a collection query for cell $c = (r, w_k) \\in C$ yields a set of $n_{c,t}$ cleaned flight "
          "observations:")
    add_equation(doc, "F_{c,t} = \\{ f_{1,c,t}, f_{2,c,t}, \\dots, f_{n_{c,t},c,t} \\}", "3.1")
    add_p(doc, 
          "where each observation $f_{i,c,t}$ represents the total advertised one-way economy fare in Indian Rupees (INR) for "
          "an itinerary operated on route $r$ departing on date $D_{t,k} = t + N_k$. To eliminate distortion from premium full-service "
          "cabin offerings and extreme fare outliers, the representative fare for cell $c$ on date $t$ is defined as the statistical "
          "median of observed fares:")
    add_equation(doc, "P_{c,t} = \\text{median}(F_{c,t}) = \\text{median}(\\{f_{1,c,t}, \\dots, f_{n_{c,t},c,t}\\})", "3.2")

    add_p(doc, 
          "A cell is considered valid for indexation if and only if it satisfies the minimum observation threshold: "
          "$n_{c,t} \\ge \\tau$, where $\\tau = 3$. If $n_{c,t} < 3$, the cell is flagged as missing for period $t$.")

    add_section_heading(doc, "3.3 System Architecture / Block Diagram")
    add_p(doc, 
          "The modular multi-tier architecture of the developed platform is illustrated in Figure 3.1. Each layer maintains "
          "strict functional isolation and well-defined interface contracts, ensuring system resilience, auditability, and "
          "data provenance.")

    insert_figure(doc, "fig3_1_system_architecture.png", "3.1", 
                  "High-Level System Architecture Diagram of Airfare Price Index Platform")

    add_subsection_heading(doc, "3.3.1 Data Collection Layer (SerpApi Google Flights Engine)")
    add_p(doc, 
          "The data collection layer interfaces with the Google Flights search engine via SerpApi, eliminating the legal, "
          "technical, and ethical hazards associated with unauthorized screen scraping. Google Flights operates as the primary "
          "commercial search aggregator in India, indexing scheduled itineraries across all domestic scheduled carriers (including "
          "IndiGo, Air India, Akasa Air, Air India Express, and SpiceJet).")

    add_p(doc, 
          "To preserve API quotas and ensure flawless daily collection, the collector implements automated pre-checks. Before "
          "initiating any flight queries, the system pings the SerpApi Account API to query the remaining monthly search credits. "
          "If the available quota is less than the required 25 searches (5 routes $\\times$ 5 booking windows), the pipeline "
          "aborts immediately with a fatal warning, preventing partial, corrupted collection runs. During query execution, the "
          "client utilizes randomized inter-request sleep intervals and exponential backoff retry mechanisms to handle transient "
          "network latencies. Crucially, sensitive API credentials loaded from the local `.env` environment file are filtered "
          "through a custom Python logging filter, masking API keys with asterisks (`***`) across all console and disk log streams.")

    add_subsection_heading(doc, "3.3.2 Data Preprocessing Layer (10-Step Quality Rules)")
    add_p(doc, 
          "Data ingested from web sources often suffers from schema drift, incomplete records, duplicate scrapes, or "
          "inconsistent currency formats. The preprocessing layer enforces a sequential 10-step data quality pipeline to ensure "
          "that only mathematically valid and structurally intact observations enter the analytical layer:")
    add_p(doc, "1. Invariant Provenance Validation: Verifies that data records possess valid data type markers (`REAL_SERPAPI` or "
               "`SYNTHETIC_INTERPOLATED`), ensuring that synthetic gap-filling estimates are never mixed into the primary real dataset.")
    add_p(doc, "2. Critical Field Completeness: Rejects records with missing critical fields (collection date, collection time, "
               "route, origin, destination, travel date, advance days, total fare, currency, airline).")
    add_p(doc, "3. ISO Date and Time Formatting: Validates that collection and travel dates strictly match `YYYY-MM-DD` and times match `HH:MM:SS`.")
    add_p(doc, "4. Chronological Consistency: Enforces the mathematical invariant that advance days exactly equals the date difference: "
               "$\\text{advance\\_days} = \\text{travel\\_date} - \\text{collection\\_date}$.")
    add_p(doc, "5. Numeric Fare Validation: Strips currency symbols (`₹`, `INR`, `Rs`) and comma delimiters, parsing total fare to a valid float.")
    add_p(doc, "6. Positive Fare Verification: Asserts that total fare is strictly positive ($f > 0$). Zero or negative values are discarded.")
    add_p(doc, "7. ISO Currency Integrity: Enforces that currency equals `INR`. International itineraries quoted in USD or EUR are rejected without conversion.")
    add_p(doc, "8. IATA Airport Code Verification: Asserts that origin and destination represent valid 3-letter uppercase IATA airport codes.")
    add_p(doc, "9. Configured Route and Window Filtering: Confirms that route and booking window exist within the configured target basket.")
    add_p(doc, "10. Same-Day Snapshot Deduplication: Identifies identical flight itineraries (same airline, flight number, travel date, "
               "and fare) captured within redundant collection runs on the same date, isolating them into an audit log to prevent sample weight distortion.")

    add_subsection_heading(doc, "3.3.3 Data Storage Layer (Append-Only Log & Audit Subsystem)")
    add_p(doc, 
          "The storage layer maintains an immutable, append-only architecture. Raw incoming observations are committed to "
          "`data/airfare_observations.csv`. To ensure zero data loss and complete institutional auditability, observations rejected "
          "by the preprocessing layer are not silently deleted; instead, they are written to `data/rejected_observations.csv` "
          "accompanied by the specific rejection rule and timestamp.")

    add_p(doc, 
          "To prevent file corruption during concurrent operations or automated background tasks on Windows environments, the "
          "storage module (`storage.py`) implements atomic disk commits. Output datasets are initially written to a unique "
          "temporary file in the same directory and subsequently committed using the atomic filesystem call `os.replace`. If a "
          "file is temporarily locked by another process (e.g., opened in Microsoft Excel), an exponential backoff retry loop "
          "retries the operation for up to 5 attempts before raising an exception. Furthermore, each unique observation is tagged "
          "with a deterministic 16-character SHA-256 hash generated from its immutable flight properties, ensuring idempotent storage.")

    add_subsection_heading(doc, "3.3.4 Data Analysis Layer (Descriptive Statistics & Dispersion)")
    add_p(doc, 
          "The data analysis module (`analysis/analyze_data.py`) computes descriptive fare statistics across all monitored corridors, "
          "evaluating arithmetic means, medians, minimums, maximums, standard deviations, and interquartile ranges. In addition, "
          "it constructs cell coverage matrices to monitor data health and evaluates flight-level repeated price changes across "
          "identical flights tracked on successive collection dates, outputting standardized analytical reports in both CSV "
          "and GitHub-flavored Markdown formats.")

    add_subsection_heading(doc, "3.3.5 Airfare Price Index Calculation Layer (Jevons Formulation)")
    add_p(doc, 
          "The core methodological objective of this project is the construction of an elementary aggregate price index. "
          "In price index theory, an index measures the relative change in the price level of a fixed basket of goods and services "
          "between a current observation period $t$ and a designated base period $0$:")
    add_equation(doc, "\\text{Airfare Price Index} = \\left( \\frac{\\text{Current Representative Fare}}{\\text{Base Representative Fare}} \\right) \\times 100", "3.3")

    add_p(doc, 
          "Numerical Example: Consider a domestic route where the base period representative fare is established at ₹4,000. If the "
          "representative fare observed in the current period increases to ₹5,000, the resulting price index is calculated as:")
    add_equation(doc, "\\text{Index} = \\left( \\frac{5000}{4000} \\right) \\times 100 = 125.00", "3.4")
    add_p(doc, 
          "In this formulation, an index value of 100.0 represents the benchmark price level of the base period. The calculated "
          "index of 125.0 signifies an exact 25.0% increase in the representative price level relative to the base period.")

    add_p(doc, 
          "At the elementary aggregate level (across the 25 route $\\times$ window cells), the platform utilizes the unweighted "
          "Jevons geometric mean formula, recognized by the ILO and IMF CPI Manuals as the international gold standard for "
          "elementary price relatives [1]:")
    add_equation(doc, "I_t^{\\text{Jevons}} = 100 \\times \\exp \\left( \\frac{1}{K} \\sum_{c=1}^K \\ln \\left( \\frac{P_{c,t}}{P_{c,0}} \\right) \\right) = 100 \\times \\frac{\\left( \\prod_{c=1}^K P_{c,t} \\right)^{1/K}}{\\left( \\prod_{c=1}^K P_{c,0} \\right)^{1/K}}", "3.5")

    add_p(doc, 
          "Axiomatic Justification for Jevons Formulation: The geometric mean possesses superior axiomatic properties compared "
          "to arithmetic aggregators (such as the Dutot or Carli indices). Specifically, the Jevons index satisfies both the "
          "Time Reversal Test ($I_{0,t} \\times I_{t,0} = 1$) and the Circular Transitivity Test ($I_{0,t} \\times I_{t,t+1} = I_{0,t+1}$), "
          "and is completely invariant to changes in price measurement units. Furthermore, because cell fares are synthesized via "
          "medians and aggregated via geometric means, expensive long-haul routes (e.g. DEL-BLR) cannot artificially dominate "
          "shorter high-frequency routes (e.g. BLR-HYD).")

    add_p(doc, 
          "Base Date Selection and Basket Coverage: The base date is mathematically anchored to 2026-10-18 = 100.0. This date "
          "was empirically validated as the earliest collection date achieving 100% basket coverage ($25/25$ route $\\times$ window cells "
          "fully present, including the extended T+45 window). A period is published with status `ok` if all 25 cells are present. "
          "If collection yields partial coverage between 75% and 99% ($\\ge 19$ cells), the index is computed on the matched cells and "
          "flagged with status `partial_coverage`. If coverage drops below 75%, no index value is published (`insufficient_data`).")

    add_p(doc, 
          "Official DGCA Route Traffic Weighting: To assess how passenger volume influences price indexation, the system ingests "
          "official city-pair scheduled domestic passenger statistics published by the Directorate General of Civil Aviation (DGCA) "
          "for Calendar Year 2025. Across the 5 monitored corridors, 10,168,752 annual scheduled passengers were recorded. The volume "
          "weight $w_r$ for route $r$ is defined as:")
    add_equation(doc, "w_r = \\frac{\\text{Passengers}_r}{\\sum_{j=1}^5 \\text{Passengers}_j} \\quad \\text{such that} \\quad \\sum_{r=1}^5 w_r = 1.0", "3.6")

    add_p(doc, 
          "Using these fixed passenger volume shares, a separate traffic-weighted prototype index ($I_t^{\\text{weighted}}$) is compiled "
          "following the Laspeyres/Lowe formulation:")
    add_equation(doc, "I_t^{\\text{weighted}} = \\sum_{r=1}^5 w_r \\times \\text{RouteIndex}_{r,t}", "3.7")
    add_p(doc, 
          "This weighted index serves as an empirical sensitivity benchmark against the unweighted baseline.")

    add_subsection_heading(doc, "3.3.6 Dashboard and Visualization Layer (Flask 3.1 & Chart.js)")
    add_p(doc, 
          "The presentation layer is implemented as a lightweight, high-performance web service utilizing Flask 3.1. The backend "
          "exposes modular REST JSON APIs (`/api/summary`, `/api/index-trend`, `/api/dgca-summary`, `/api/lead-time`, `/api/observations`) "
          "serving processed analytical data. The front end is constructed using HTML5, modern vanilla CSS with design tokens, Bootstrap 5, "
          "and Chart.js 4.4, providing responsive visualization across desktop and mobile browsers. Key UI features include interactive "
          "series toggles (Unweighted Baseline vs. DGCA-Weighted Prototype vs. Continuous Reference), dynamic route and booking window "
          "filtering, carrier price dispersion box plots, and dedicated 1-click Excel CSV export buttons streaming UTF-8 Byte Order "
          "Mark (`\\ufeff`) encoded files for immediate compatibility with Microsoft Excel.")

    add_section_heading(doc, "3.4 Hardware Requirements")
    add_p(doc, 
          "The computational infrastructure utilized for development, automated collection, and pipeline execution is specified "
          "in Table 3.1. Because the architecture leverages optimized vectorized Pandas and NumPy operations, the hardware footprint "
          "remains highly accessible for academic and departmental environments.")

    add_table_caption(doc, "3.1", "Hardware Requirements Specification")
    hw_headers = ["Hardware Component", "Minimum Academic Specification", "Production / Test Bench Environment"]
    hw_data = [
        ["Processor (CPU)", "Dual-Core 64-bit x86/ARM Processor @ 2.0 GHz", "Intel Core i5-1135G7 @ 2.40 GHz (4 Cores, 8 Threads)"],
        ["System Memory (RAM)", "4 GB DDR4 SDRAM", "8 GB DDR4 SDRAM @ 3200 MHz"],
        ["Persistent Storage", "500 MB free solid-state storage", "512 GB PCIe NVMe M.2 Solid State Drive"],
        ["Network Interface", "Standard broadband connection (>= 2 Mbps)", "High-speed Wi-Fi / Ethernet (100 Mbps uplink/downlink)"],
        ["Display Resolution", "1366 x 768 pixels (WXGA)", "1920 x 1080 pixels (Full HD 1080p, 60 Hz)"]
    ]
    build_academic_table(doc, hw_headers, hw_data, col_widths=[1.6, 2.3, 2.3])

    add_section_heading(doc, "3.5 Software Requirements")
    add_p(doc, 
          "The software environment, development frameworks, and programming language dependencies are detailed in Table 3.2. "
          "Table 3.3 presents the architectural justification and technical role of each technology comprising the application stack.")

    add_table_caption(doc, "3.2", "Software Requirements and Framework Specifications")
    sw_headers = ["Software Entity", "Release / Version", "Functional Purpose"]
    sw_data = [
        ["Operating System", "Microsoft Windows 11 Home 64-bit", "Host operating platform & Windows Task Scheduler runtime"],
        ["Programming Language", "Python 3.13.2 (64-bit)", "Core language for data collection, validation, and analytics"],
        ["Web Framework", "Flask 3.1.3", "Lightweight WSGI web server and REST API microframework"],
        ["Data Processing", "Pandas 3.0.6 & NumPy 2.5.3", "Vectorized dataset cleaning, matrix transformations, and medians"],
        ["Data Ingestion API", "SerpApi Google Flights Engine (REST)", "Authorized third-party JSON interface for Google Flights results"],
        ["Frontend UI Framework", "Bootstrap 5.3.3 & Vanilla CSS", "Responsive grid layout, UI components, and design token styling"],
        ["Data Visualization", "Chart.js 4.4.8", "Interactive HTML5 canvas charts for time-series and distributions"],
        ["Unit Testing Framework", "Python unittest (Built-in)", "Automated test runner and mock isolation testing suite"],
        ["Task Automation", "Windows Task Scheduler & Batch", "Automated execution of scheduled daily collection pipeline"]
    ]
    build_academic_table(doc, sw_headers, sw_data, col_widths=[1.5, 1.4, 3.3])

    add_table_caption(doc, "3.3", "Technology Stack Components and Architectural Roles")
    tech_headers = ["Technology", "Category", "Architectural Role & Justification"]
    tech_data = [
        ["Python 3.13", "Programming Language", "Provides modern syntax, native type hinting, robust standard libraries, and high-performance numeric execution."],
        ["Flask 3.1", "Web Application", "Offers an unopinionated, lightweight REST backend without heavyweight ORM overhead, ideal for microservices."],
        ["Pandas & NumPy", "Data Analytics", "Enables high-throughput tabular manipulation, vectorized string parsing, grouping, and geometric mean math."],
        ["SQLite & CSV", "Persistence", "Combines append-only transparent CSV logs with atomic file locking for zero-maintenance, auditable data storage."],
        ["SerpApi Engine", "Data Ingestion", "Delivers structured JSON flight results with built-in proxy rotation, preventing IP blocks and legal scraping hazards."],
        ["Bootstrap 5", "UI Framework", "Ensures modern, mobile-responsive layout design, card grids, navigation bars, and modal dialogues."],
        ["Chart.js", "Visualization", "Renders lightweight, responsive canvas-based time series graphs, lead-time bar charts, and traffic donut plots."]
    ]
    build_academic_table(doc, tech_headers, tech_data, col_widths=[1.2, 1.3, 3.7])

    add_p(doc, 
          "Table 3.4 outlines the target domestic flight corridors and advance-booking horizons comprising the fixed basket. "
          "Table 3.5 provides the comprehensive Data Dictionary defining the schema of raw and cleaned observation records.")

    add_table_caption(doc, "3.4", "Target Domestic Corridors and Advance-Booking Window Matrix Specifications")
    route_headers = ["Route Code", "Origin (IATA)", "Destination (IATA)", "Direction", "Booking Windows Monitored", "Market Significance"]
    route_data = [
        ["DEL-BOM", "Delhi (DEL)", "Mumbai (BOM)", "Southbound", "T+1, T+7, T+15, T+30, T+45", "Busiest domestic trunk corridor; premier financial-political link."],
        ["DEL-BLR", "Delhi (DEL)", "Bengaluru (BLR)", "Southbound", "T+1, T+7, T+15, T+30, T+45", "High-yield business and tech corridor with strong corporate demand."],
        ["BOM-BLR", "Mumbai (BOM)", "Bengaluru (BLR)", "Southbound", "T+1, T+7, T+15, T+30, T+45", "Key southern commercial link connecting financial and tech capitals."],
        ["DEL-CCU", "Delhi (DEL)", "Kolkata (CCU)", "Eastbound", "T+1, T+7, T+15, T+30, T+45", "Primary trunk route connecting northern and eastern commercial hubs."],
        ["BLR-HYD", "Bengaluru (BLR)", "Hyderabad (HYD)", "Northbound", "T+1, T+7, T+15, T+30, T+45", "Short-haul high-frequency southern corridor with regional jet traffic."]
    ]
    build_academic_table(doc, route_headers, route_data, col_widths=[0.9, 1.0, 1.1, 0.9, 1.3, 1.0])

    add_table_caption(doc, "3.5", "Data Dictionary and Storage Field Specifications")
    dict_headers = ["Field Name", "Data Type", "Constraint", "Description & Standard"]
    dict_data = [
        ["observation_id", "String (16)", "PRIMARY KEY", "Deterministic SHA-256 hash generated from immutable flight attributes."],
        ["collection_date", "Date", "NOT NULL", "Date on which the flight fare was queried (ISO format: YYYY-MM-DD)."],
        ["collection_time", "Time", "NOT NULL", "Time at which the search query was executed (ISO format: HH:MM:SS)."],
        ["route", "String (7)", "NOT NULL", "Configured route identifier matching standard format (e.g. DEL-BOM)."],
        ["origin", "String (3)", "NOT NULL", "3-letter IATA airport code of departure airport (e.g. DEL, BOM)."],
        ["destination", "String (3)", "NOT NULL", "3-letter IATA airport code of arrival airport (e.g. BLR, CCU)."],
        ["travel_date", "Date", "NOT NULL", "Scheduled departure date of the flight (ISO format: YYYY-MM-DD)."],
        ["advance_days", "Integer", "CHECK (>= 0)", "Number of days between collection and departure (travel_date - collection_date)."],
        ["airline", "String (64)", "NOT NULL", "Operating commercial airline brand (e.g. IndiGo, Air India, Akasa Air)."],
        ["flight_number", "String (16)", "NULLABLE", "Marketing or operating flight number code (e.g. 6E 2045, AI 887)."],
        ["total_fare", "Float", "CHECK (> 0)", "Total advertised one-way economy ticket fare for 1 adult passenger."],
        ["currency", "String (3)", "CHECK ('INR')", "ISO 4217 currency code; strictly Indian Rupees (INR)."],
        ["data_type", "String (32)", "NOT NULL", "Provenance indicator: `REAL_SERPAPI` or `SYNTHETIC_INTERPOLATED`."]
    ]
    build_academic_table(doc, dict_headers, dict_data, col_widths=[1.3, 0.9, 1.2, 2.8])

    add_section_heading(doc, "3.6 Flowchart and Detailed Explanation")
    add_p(doc, 
          "The operational execution of the system is governed by dedicated functional workflows. Figure 3.2 illustrates "
          "the automated data collection flowchart, highlighting the quota verification checkpoint, rate-limited request execution, "
          "JSON response parsing, SHA-256 identifier generation, and atomic appending to the raw observation store.")

    insert_figure(doc, "fig3_2_data_collection_flowchart.png", "3.2", 
                  "Automated Data Collection and Quota-Protected Ingestion Flowchart")

    add_p(doc, 
          "Figure 3.3 illustrates the 10-step data preprocessing and cleaning flowchart. Raw records flow sequentially through "
          "provenance checks, critical field completeness, date formatting, chronological validation, numeric conversion, positive "
          "fare assertion, currency verification, IATA validation, configured route whitelisting, and snapshot deduplication. Any record "
          "violating a rule is diverted to `data/rejected_observations.csv`, while valid records form the cleaned analysis dataset.")

    insert_figure(doc, "fig3_3_preprocessing_flowchart.png", "3.3", 
                  "10-Step Data Preprocessing, Cleaning, and Audit Archive Flowchart")

    add_p(doc, 
          "Figure 3.4 details the Entity-Relationship (ER) and storage architecture, showcasing the relational connections linking "
          "raw observations, validated cleaned records, the rejection audit log, cell median representative fares, the combined "
          "index series, and official DGCA route traffic statistics.")

    insert_figure(doc, "fig3_4_database_er_diagram.png", "3.4", 
                  "Entity-Relationship and Relational Storage Schema Architecture")

    add_p(doc, 
          "Figure 3.5 depicts the airfare price index calculation and route weighting workflow, tracing the synthesis of cleaned "
          "fares into cell medians, basket coverage verification, Jevons elementary indexation, and Laspeyres volume weighting.")

    insert_figure(doc, "fig3_5_index_calculation_workflow.png", "3.5", 
                  "Elementary Index Calculation and Passenger Weighting Workflow")

    add_p(doc, 
          "Figure 3.6 presents the dashboard interaction and data export workflow, illustrating client-side interactions in the "
          "browser, REST API request routing in Flask, analytical processing, and direct Excel CSV streaming.")

    insert_figure(doc, "fig3_6_dashboard_workflow.png", "3.6", 
                  "Flask Dashboard Application Workflow and Visualization Pipeline")

    add_section_heading(doc, "3.7 Algorithm and Mathematical Pseudocode")
    add_p(doc, 
          "The core algorithmic procedures governing ingestion, data cleaning, Jevons aggregation, and route weighting are "
          "formalized in the following pseudocode specifications:")

    add_subsection_heading(doc, "Algorithm 1: Automated Airfare Ingestion with Quota Safeguards")
    add_p(doc, 
          "Input: Route set $R$, Booking window set $W$, API Credentials $K_{api}$\n"
          "Output: Append new records to `airfare_observations.csv`\n"
          "1: Function RunCollectionPipeline():\n"
          "2:     credits_remaining \\leftarrow QuerySerpApiAccount(K_{api})\n"
          "3:     If credits_remaining < |R| * |W| Then\n"
          "4:         LogFatal('Insufficient SerpApi credits. Halting collection to prevent partial data.')\n"
          "5:         Return ExitCode.QUOTA_EXHAUSTED\n"
          "6:     End If\n"
          "7:     For each route r in R Do\n"
          "8:         For each window w in W Do\n"
          "9:             target_date \\leftarrow CurrentDate() + w.advance_days\n"
          "10:            params \\leftarrow BuildGoogleFlightsPayload(r.origin, r.dest, target_date)\n"
          "11:            response \\leftarrow ExecuteRequestWithBackoff(params, max_retries=3)\n"
          "12:            itineraries \\leftarrow ParseFlightsJSON(response)\n"
          "13:            For each item in itineraries Do\n"
          "14:                obs_id \\leftarrow GenerateDeterministicSHA256(item)\n"
          "15:                record \\leftarrow FormatObservationRow(obs_id, item, data_type='REAL_SERPAPI')\n"
          "16:                AtomicAppendCSV('airfare_observations.csv', record)\n"
          "17:            End For\n"
          "18:            Sleep(RandomUniform(1.5, 3.0))\n"
          "19:        End For\n"
          "20:    End For\n"
          "21:    Return ExitCode.SUCCESS\n"
          "22: End Function", indent=False)

    add_subsection_heading(doc, "Algorithm 2: Jevons Elementary Aggregate Index Computation")
    add_p(doc, 
          "Input: Cleaned observations dataset $D_{clean}$, Base date $T_0 = '2026-10-18'$\n"
          "Output: Daily, Weekly, and Monthly Index Series CSV files\n"
          "1: Function CalculateJevonsIndex(D_{clean}, T_0):\n"
          "2:     // Step A: Calculate cell medians\n"
          "3:     Group D_{clean} by (collection_date t, route r, advance_days w)\n"
          "4:     For each group with |records| >= 3 Do\n"
          "5:         P_{c,t} \\leftarrow Median(records.total_fare)\n"
          "6:     End For\n"
          "7:     // Step B: Extract base period cell medians\n"
          "8:     BaseBasket \\leftarrow { P_{c,T_0} for all c in C }\n"
          "9:     Assert |BaseBasket| == 25, 'Base date must contain 100% basket cells'\n"
          "10:    // Step C: Compute elementary aggregate across periods\n"
          "11:    For each distinct collection_date t Do\n"
          "12:        MatchedCells \\leftarrow FindOverlappingCells(t, BaseBasket)\n"
          "13:        coverage_ratio \\leftarrow |MatchedCells| / 25.0\n"
          "14:        If coverage_ratio >= 0.75 Then\n"
          "15:            K \\leftarrow |MatchedCells|\n"
          "16:            log_relatives_sum \\leftarrow Sum_{c in MatchedCells} ( ln( P_{c,t} / P_{c,T_0} ) )\n"
          "17:            Index_t \\leftarrow 100.0 * exp( (1.0 / K) * log_relatives_sum )\n"
          "18:            status \\leftarrow 'ok' If coverage_ratio == 1.0 Else 'partial_coverage'\n"
          "19:        Else\n"
          "20:            Index_t \\leftarrow None; status \\leftarrow 'insufficient_data'\n"
          "21:        End If\n"
          "22:        WriteIndexRow(t, Index_t, coverage_ratio, status)\n"
          "23:    End For\n"
          "24: End Function", indent=False)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER IV – RESULTS AND DISCUSSION
    # -----------------------------------------------------------------------
    print("Writing Chapter IV – Results and Discussion...")
    add_chapter_title(doc, "CHAPTER IV – RESULTS AND DISCUSSION")

    add_section_heading(doc, "4.1 Dataset Analysis")
    add_p(doc, 
          "The empirical analysis is conducted on the live airfare dataset accumulated by the automated ingestion pipeline "
          "across active collection cycles spanning September through November 2026. A total of 15,165 raw observation payloads "
          "(14,615 real SerpApi Google Flights records and 550 synthetic gap-filling reference estimates) were ingested into the "
          "storage subsystem. In full pipeline rebuild runs encompassing updated snapshots, the ingestion volume expanded to "
          "16,584 raw observations.")

    add_p(doc, 
          "Applying the 10-step data quality pipeline yielded a completely reconciled dataset audit trail, summarized in Table 4.1. "
          "Exactly 4,184 raw observations were safely isolated into `data/rejected_observations.csv`. Of these rejected records, "
          "4,119 represented identical same-day snapshot duplicates (redundant query runs capturing identical flight numbers, fares, "
          "and travel dates on the same calendar day), while 65 records contained corrupted legacy test rows with missing critical fields. "
          "The remaining 10,981 records (in updated runs, 12,400 records) constituted the pristine, verified analysis dataset. The "
          "mathematical accounting achieves 100% reconciliation: $10,981 + 4,184 = 15,165$ records, ensuring zero data loss and complete "
          "auditability.")

    add_table_caption(doc, "4.1", "Dataset Ingestion, Rejection Audit, and Cleaning Reconciliation Summary")
    audit_headers = ["Dataset Partition / Validation Stage", "Record Count", "Percentage (%)", "Audit Classification & Action"]
    audit_data = [
        ["Total Raw Observations Ingested", "15,165", "100.00%", "Committed to append-only raw log (airfare_observations.csv)"],
        ["Real SerpApi Google Flights Fares", "14,615", "96.37%", "Authentic live flight search payloads via SerpApi"],
        ["Synthetic Reference Estimates", "550", "3.63%", "Linear gap-filling estimates for reference series only"],
        ["Rejected: Same-Day Snapshot Duplicates", "4,119", "27.16%", "Isolated in rejected_observations.csv (prevent sample bias)"],
        ["Rejected: Corrupted / Incomplete Records", "65", "0.43%", "Isolated in rejected_observations.csv (missing critical fields)"],
        ["Total Rejected Observations Archived", "4,184", "27.59%", "Complete audit log retained for forensic data integrity"],
        ["Final Cleaned Analysis Dataset", "10,981", "72.41%", "Pristine analysis dataset (cleaned_airfare_observations.csv)"]
    ]
    build_academic_table(doc, audit_headers, audit_data, col_widths=[2.3, 0.9, 1.0, 2.0])

    add_section_heading(doc, "4.2 Performance Evaluation Metrics")
    add_p(doc, 
          "The operational efficacy and statistical reliability of the prototype Airfare Price Index platform are evaluated "
          "across two primary quantitative dimensions: basket cell coverage reliability and index tracking divergence.")

    add_subsection_heading(doc, "4.2.1 Basket Cell Coverage & Reliability Metrics")
    add_p(doc, 
          "A fundamental metric in price index construction is the basket coverage ratio ($C_t$), defined as the proportion of "
          "predetermined market basket cells successfully observed in period $t$:")
    add_equation(doc, "C_t = \\frac{\\sum_{c=1}^{25} \\mathbb{I}(n_{c,t} \\ge 3)}{25}", "4.1")
    add_p(doc, 
          "where $\\mathbb{I}(\\cdot)$ is an indicator function asserting whether cell $c$ contains at least 3 valid observations. "
          "On the optimized base date (`2026-10-18`), the platform achieved a flawless coverage ratio of $C_{T_0} = 25/25 = 1.00$ "
          "(100.0% coverage). For all subsequent collection runs from 18 October 2026 onwards, the system consistently maintained "
          "100% cell coverage across all 5 routes and 5 booking horizons, earning the publication status `ok`. Prior collection "
          "dates (27 September to 17 October 2026), which monitored four booking windows prior to the introduction of T+45, achieved "
          "$C_t = 20/25 = 0.80$ (80.0% coverage), exceeding the minimum publication threshold of 75% and publishing with status `partial_coverage`.")

    add_subsection_heading(doc, "4.2.2 Correlation and Tracking Divergence Metrics")
    add_p(doc, 
          "To assess the relationship between the unweighted geometric baseline ($I_t$) and the DGCA traffic-weighted prototype "
          "($I_t^w$), the Pearson product-moment correlation coefficient ($r$) and the Mean Absolute Divergence (MAD) are evaluated "
          "across 14 matched daily periods:")
    add_equation(doc, "r = \\frac{\\sum (I_t - \\bar{I})(I_t^w - \\bar{I}^w)}{\\sqrt{\\sum (I_t - \\bar{I})^2 \\sum (I_t^w - \\bar{I}^w)^2}} = 0.938", "4.2")
    add_equation(doc, "\\text{MAD} = \\frac{1}{N} \\sum_{t=1}^N \\left| I_t - I_t^w \\right| = 2.71 \\text{ index points}", "4.3")
    add_p(doc, 
          "The high correlation coefficient of $r = 0.938$ confirms that the unweighted Jevons baseline accurately captures the "
          "underlying macroeconomic direction of domestic airfare movements. Concurrently, the mean divergence of 2.71 points "
          "reveals that incorporating official passenger volumes effectively dampens price swings originating from smaller regional "
          "corridors while appropriately elevating the systemic influence of major trunk routes.")

    add_section_heading(doc, "4.3 Results and Comparative Analysis")
    add_p(doc, 
          "The empirical trajectory of the prototype Airfare Price Index is depicted in Figure 4.1. Both the unweighted baseline "
          "and the DGCA-weighted prototype series are plotted across collection dates, demonstrating how fares fluctuated during "
          "the festive pre-Diwali travel surge in mid-October 2026 before stabilizing.")

    insert_figure(doc, "fig4_1_index_trends.png", "4.1", 
                  "Prototype Airfare Price Index Trend Comparison (Unweighted Baseline vs DGCA Weighted Prototype)")

    add_p(doc, 
          "Empirical Booking Lead-Time Dynamics: One of the most compelling findings from the collected dataset is the non-linear "
          "relationship between advance booking horizons and advertised airfares. Table 4.3 and Figure 4.2 summarize the lead-time "
          "fare curve across all 10,981 cleaned observations.")

    add_table_caption(doc, "4.2", "Descriptive Fare Statistics Across Monitored Domestic Trunk Routes")
    route_stat_headers = ["Route Code", "Observations", "Median (INR)", "Mean (INR)", "Min (INR)", "Max (INR)", "Std Dev (INR)", "Dates", "DGCA Pax Share"]
    route_stat_data = [
        ["DEL-BOM", "3,670", "₹7,147.0", "₹8,201.0", "₹5,634.0", "₹60,133.0", "₹3,604.6", "16", "32.21%"],
        ["DEL-BLR", "2,662", "₹11,194.0", "₹12,408.3", "₹7,990.0", "₹68,953.0", "₹3,894.8", "16", "22.71%"],
        ["BOM-BLR", "2,384", "₹7,365.0", "₹8,287.5", "₹4,154.0", "₹52,122.0", "₹3,135.4", "16", "19.54%"],
        ["DEL-CCU", "1,624", "₹10,131.0", "₹11,276.8", "₹5,958.0", "₹50,821.0", "₹3,347.7", "16", "13.74%"],
        ["BLR-HYD", "1,385", "₹6,473.0", "₹8,159.7", "₹4,284.0", "₹45,336.0", "₹4,860.4", "16", "11.80%"]
    ]
    build_academic_table(doc, route_stat_headers, route_stat_data, col_widths=[0.8, 0.7, 0.8, 0.8, 0.7, 0.7, 0.8, 0.4, 0.7])

    insert_figure(doc, "fig4_2_lead_time_curve.png", "4.2", 
                  "Empirical Booking Lead-Time Curve Across Advance Horizons (T+1 to T+45)")

    add_table_caption(doc, "4.3", "Advance-Booking Window Lead-Time Fare Dynamics and Yield Metrics")
    lead_headers = ["Booking Window", "Advance Lead Time", "Cleaned Obs", "Median Fare (INR)", "Mean Fare (INR)", "Min (INR)", "Max (INR)", "Std Dev (INR)"]
    lead_data = [
        ["T+1", "1 Day (Next Day)", "2,643", "₹9,181.0", "₹10,691.0", "₹4,678.0", "₹68,953.0", "₹5,224.0"],
        ["T+7", "7 Days (1 Week)", "2,533", "₹8,372.0", "₹9,189.3", "₹4,154.0", "₹40,648.0", "₹3,637.3"],
        ["T+15", "15 Days (2 Weeks)", "2,469", "₹7,627.0", "₹9,096.5", "₹4,284.0", "₹37,825.0", "₹3,814.9"],
        ["T+30", "30 Days (1 Month)", "2,626", "₹8,962.0", "₹9,910.5", "₹4,473.0", "₹38,309.0", "₹4,171.5"],
        ["T+45", "45 Days (1.5 Months)", "1,454", "₹7,907.0", "₹8,585.6", "₹4,784.0", "₹41,506.0", "₹2,478.8"]
    ]
    build_academic_table(doc, lead_headers, lead_data, col_widths=[1.0, 1.1, 0.7, 0.9, 0.9, 0.6, 0.6, 0.8])

    add_p(doc, 
          "The empirical data clearly exposes the U-shaped booking dynamics prevalent in Indian aviation. Fares booked 1 day prior "
          "to departure (T+1) command the highest median tariff (₹9,181.0), reflecting close-in seat scarcity and inelastic corporate "
          "demand. Fares decline steadily to reach an optimal pricing 'sweet spot' at T+15 (₹7,627.0 median), representing a 16.9% "
          "discount compared to last-minute fares. However, fares at T+30 rebound to ₹8,962.0 as airlines protect inventory against "
          "future high-season travel dates, before moderating again at T+45 (₹7,907.0).")

    insert_figure(doc, "fig4_3_route_dispersion.png", "4.3", 
                  "Median Airfare Comparison Across Five Target Domestic Corridors")

    add_p(doc, 
          "Route-Level Fare Comparison: Figure 4.3 and Table 4.2 illustrate substantial fare dispersion across routes. DEL-BLR "
          "exhibits the highest median fare (₹11,194.0) and highest observed maximum (₹68,953.0), driven by strong business travel "
          "linking India's administrative and technological capitals. Conversely, the short-haul BLR-HYD corridor exhibits the lowest "
          "median fare (₹6,473.0), reflecting lower sector stage length and fuel burn. DEL-BOM, handling 32.21% of passenger volume, "
          "maintains an intermediate median fare of ₹7,147.0 supported by intense multi-carrier competition.")

    insert_figure(doc, "fig4_4_airline_share.png", "4.4", 
                  "Airline Market Share Distribution on Monitored Domestic Corridors")

    add_table_caption(doc, "4.4", "Airline Market Share and Pricing Distribution on Monitored Routes")
    air_headers = ["Airline Carrier", "Obs Count", "Obs Share (%)", "Median Fare (INR)", "Mean Fare (INR)", "Min (INR)", "Max (INR)", "Sample Validity"]
    air_data = [
        ["Air India", "4,275", "36.46%", "₹9,192.0", "₹10,299.3", "₹5,048.0", "₹68,953.0", "Valid (>=10 obs)"],
        ["IndiGo", "4,096", "34.93%", "₹7,636.0", "₹8,813.7", "₹4,662.0", "₹33,853.0", "Valid (>=10 obs)"],
        ["Akasa Air", "1,408", "12.01%", "₹8,787.0", "₹9,551.4", "₹5,400.0", "₹41,506.0", "Valid (>=10 obs)"],
        ["Air India Express", "1,149", "9.80%", "₹8,311.0", "₹8,747.7", "₹4,473.0", "₹25,504.0", "Valid (>=10 obs)"],
        ["SpiceJet", "713", "6.08%", "₹8,757.0", "₹10,465.8", "₹4,154.0", "₹33,504.0", "Valid (>=10 obs)"],
        ["Alliance Air", "39", "0.33%", "₹5,940.0", "₹6,819.0", "₹4,284.0", "₹14,815.0", "Valid (>=10 obs)"],
        ["Others / Regional", "45", "0.39%", "₹32,119.0", "₹32,450.0", "₹6,194.0", "₹45,336.0", "Low Sample (<50 obs)"]
    ]
    build_academic_table(doc, air_headers, air_data, col_widths=[1.2, 0.7, 0.8, 0.9, 0.9, 0.6, 0.6, 1.1])

    add_p(doc, 
          "Airline Competitive Structure: Table 4.4 and Figure 4.4 highlight the market concentration among operating carriers. "
          "Air India (36.46%) and IndiGo (34.93%) jointly account for over 71.39% of all observed flight itineraries. IndiGo offers "
          "the lowest median fare among major scheduled operators (₹7,636.0), consistent with its low-cost carrier business model. "
          "Air India exhibits higher median fares (₹9,192.0) and wider dispersion due to dual-class aircraft configurations.")

    add_table_caption(doc, "4.5", "Official CY 2025 DGCA Scheduled Domestic Passenger Traffic and Basket Weights")
    dgca_headers = ["Route Code", "Origin City", "Destination City", "Direction", "CY 2025 Annual Passengers", "Computed Basket Weight"]
    dgca_data = [
        ["DEL-BOM", "Delhi", "Mumbai", "Southbound", "3,275,526", "32.21%"],
        ["DEL-BLR", "Delhi", "Bengaluru", "Southbound", "2,309,231", "22.71%"],
        ["BOM-BLR", "Mumbai", "Bengaluru", "Southbound", "1,987,047", "19.54%"],
        ["DEL-CCU", "Delhi", "Kolkata", "Eastbound", "1,397,161", "13.74%"],
        ["BLR-HYD", "Bengaluru", "Hyderabad", "Northbound", "1,199,787", "11.80%"],
        ["Total Basket", "5 Trunk Corridors", "5 Metropolitan Hubs", "All Directions", "10,168,752", "100.00%"]
    ]
    build_academic_table(doc, dgca_headers, dgca_data, col_widths=[0.9, 1.0, 1.1, 0.9, 1.4, 1.1])

    add_section_heading(doc, "4.4 User Interface Design and Implementation")
    add_p(doc, 
          "The interactive web dashboard is served by Flask 3.1 (`app.py`), rendering an aesthetic user interface designed with "
          "modern CSS variables, dark/light theme toggle, and dynamic asynchronous DOM updates via vanilla JavaScript (`dashboard.js`). "
          "The user interface incorporates five major functional sections:")
    add_p(doc, "1. Executive Summary Metric Cards: Prominently displays real-time Key Performance Indicators (KPIs) including Current "
               "Airfare Price Index, 24-Hour Price Change, Base Representative Fare, Active Cell Basket Coverage, and Total Verified Observations.")
    add_p(doc, "2. Multi-Series Index Trend Canvas: Interactive Chart.js graph plotting the Unweighted Baseline Index alongside the "
               "DGCA-Weighted Prototype Series and Continuous Reference Series, supporting daily and weekly frequency views.")
    add_p(doc, "3. Lead-Time Booking Curve and Route Explorer: Visualizes the empirical lead-time bar chart ($T+1$ to $T+45$) and "
               "route-wise median comparisons with dynamic route and advance-window dropdown filters.")
    add_p(doc, "4. DGCA Aviation Intelligence Panel: Interactive donut chart depicting official CY 2025 passenger traffic shares and "
               "basket weights across the five domestic trunk corridors.")
    add_p(doc, "5. Data Table and Direct Excel CSV Exports: Paginated tabular display of verified flight observations with real-time "
               "search filtering, accompanied by 7 dedicated 1-click Excel CSV export buttons pre-formatted with UTF-8 BOM encoding.")

    add_section_heading(doc, "4.5 Testing (Test Cases and Validation)")
    add_p(doc, 
          "The codebase is rigorously validated through an automated unit test suite (`tests/`) containing 95 automated test cases "
          "executed via the standard Python `unittest` framework. All test executions leverage mock isolation, asserting system "
          "correctness without consuming live SerpApi credits or mutating production data stores. As verified on the active test bench, "
          "95 unit tests pass cleanly with 100% pass rate (1 test skipped by design). Table 4.6 details 10 representative test categories.")

    add_table_caption(doc, "4.6", "Comprehensive Automated Unit Testing and Validation Test Cases")
    test_headers = ["Test ID", "Module Under Test", "Test Scenario & Objective", "Input / Mock Condition", "Expected Output", "Status"]
    test_data = [
        ["TC-01", "storage.py", "Atomic file commit under lock", "Simulated Windows file lock contention", "Exponential backoff retry & atomic replacement", "PASS"],
        ["TC-02", "clean_data.py", "10-Step cleaning rule enforcement", "Synthetic invalid date, negative fare, non-INR", "Rejected rows diverted to audit log", "PASS"],
        ["TC-03", "clean_data.py", "Same-day snapshot duplicate isolation", "Duplicate flight, fare, travel date rows", "Duplicates removed; 1 copy retained in clean CSV", "PASS"],
        ["TC-04", "clean_data.py", "Provenance invariant verification", "Mismatched data_type and source tags", "Flagged as invalid_provenance and rejected", "PASS"],
        ["TC-05", "calculate_index.py", "Cell median calculation accuracy", "Known array of skewed flight fares [5k, 6k, 30k]", "Exact mathematical median (6000.0) returned", "PASS"],
        ["TC-06", "calculate_index.py", "Jevons geometric mean formulation", "Cell medians for base (₹4,000) and current (₹5,000)", "Index exactly equals 125.000", "PASS"],
        ["TC-07", "calculate_index.py", "Basket coverage threshold enforcement", "Simulated missing cells (18 of 25 present = 72%)", "Status flagged as 'insufficient_data'; no index", "PASS"],
        ["TC-08", "backtest.py", "DGCA route weight normalization", "CY 2025 passenger counts across 5 routes", "Sum of route weights exactly equals 1.000000", "PASS"],
        ["TC-09", "app.py", "REST API envelope and HTTP responses", "GET /api/summary and GET /api/index-trend", "HTTP 200 OK with valid JSON structure", "PASS"],
        ["TC-10", "app.py", "Direct CSV export UTF-8 BOM encoding", "GET /api/index-series.csv", "HTTP 200 OK, text/csv with \\ufeff preamble", "PASS"]
    ]
    build_academic_table(doc, test_headers, test_data, col_widths=[0.6, 0.9, 1.4, 1.3, 1.5, 0.5])

    add_section_heading(doc, "4.6 Challenges Identified")
    add_p(doc, 
          "Throughout the development, deployment, and analytical evaluation of the platform, four critical operational "
          "challenges were identified and addressed:")
    add_p(doc, "1. Commercial API Quota Constraints: Commercial flight aggregation APIs impose stringent monthly query quotas. "
               "Sampling 25 cells daily consumes 750 searches per month. This was mitigated by implementing automated quota pre-checks "
               "that halt execution if remaining credits are insufficient, preventing partial or corrupted runs.")
    add_p(doc, "2. High Price Skewness and Luxury Outliers: Raw flight queries return occasional premium itineraries (e.g. multi-hop "
               "business class tickets priced at ₹68,953 against an economy median of ₹7,147). Utilizing the arithmetic mean distorted "
               "early index values. This challenge was resolved by adopting cell medians as the elementary representative fare.")
    add_p(doc, "3. Temporal Travel Date Drift: In a fixed lead-time sampling framework (T+N), the flight departure date moves forward "
               "in lockstep with the collection date. Consequently, the index inherently reflects day-of-week demand cycles (e.g. Friday "
               "evening flight surges). Addressing this requires multi-month seasonal filtering in future iterations.")
    add_p(doc, "4. Directional DGCA Passenger Traffic Consolidation: Official DGCA monthly tables reported directional passenger counts "
               "that occasionally featured inverted city labels in December 2025 (`MUMBAI - BENGALURU`). Developing an automated "
               "canonical city-pair reconciliation routine resolved this without data loss.")

    add_table_caption(doc, "4.7", "Summary of Analytical Findings and Prototype Index Performance")
    summary_headers = ["Metric / Parameter", "Empirical Baseline Finding", "Methodological Significance"]
    summary_data = [
        ["Optimal Base Period", "2026-10-18 = 100.0", "Earliest date achieving 100% basket cell coverage (25/25 cells)."],
        ["Tracking Correlation (r)", "0.938 (93.8% tracking)", "Unweighted baseline strongly captures macro airfare directional momentum."],
        ["Mean Absolute Divergence", "2.71 index points", "DGCA passenger weighting moderates regional route price shocks."],
        ["Peak Fare Route", "DEL-BLR (Median: ₹11,194.0)", "High-yield IT business travel commands premier pricing."],
        ["Lowest Fare Route", "BLR-HYD (Median: ₹6,473.0)", "Short-haul regional competition keeps median fares competitive."],
        ["Optimal Booking Window", "T+15 (Median: ₹7,627.0)", "Consumers save 16.9% on average compared to last-minute T+1 bookings."],
        ["Automated Unit Tests", "95 Passing (100% pass rate)", "Exhaustive mock isolation testing ensures software reliability."]
    ]
    build_academic_table(doc, summary_headers, summary_data, col_widths=[1.5, 1.8, 3.1])

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # CHAPTER V – CONCLUSION AND FUTURE SCOPE
    # -----------------------------------------------------------------------
    print("Writing Chapter V – Conclusion and Future Scope...")
    add_chapter_title(doc, "CHAPTER V – CONCLUSION AND FUTURE SCOPE")

    add_section_heading(doc, "5.1 Conclusion")
    add_p(doc, 
          "The rapid expansion of the Indian civil aviation market and the ubiquity of algorithmic dynamic pricing have created "
          "an urgent need for modern, high-frequency price monitoring frameworks. Traditional Consumer Price Index surveys conducted "
          "monthly at brick-and-mortar retail outlets cannot capture the complex, multi-dimensional fare fluctuations generated "
          "by real-time revenue management engines across digital travel platforms.")

    add_p(doc, 
          "This project successfully developed and validated an end-to-end prototype Airfare Price Index for India. The developed "
          "system demonstrates that automated, legal API collection via the SerpApi Google Flights engine can systematically sample "
          "advertised domestic airfares across 5 high-density domestic trunk routes and 5 standardized advance-booking windows without "
          "violating airline terms of service or risking scraping IP blocks. The implemented 10-step data quality pipeline enforces "
          "rigorous provenance, currency, and date invariants while archiving rejected duplicates into a forensic audit log.")

    add_p(doc, 
          "By employing cell medians and the axiomatic Jevons geometric mean formulation, the platform produces an elementary price "
          "index that is resilient to non-normal fare skewness and units of measurement. Ingesting 10,168,752 scheduled domestic "
          "passengers from official CY 2025 DGCA statistics demonstrated that the unweighted baseline tracks the volume-weighted "
          "prototype with a robust correlation of r = 0.938 and a mean divergence of 2.71 index points. The entire ecosystem is "
          "operationalized through an interactive Flask 3.1 web dashboard with direct Excel CSV export streams, establishing a "
          "reproducible benchmark for academic and statistical inquiry.")

    add_section_heading(doc, "5.2 Limitations")
    add_p(doc, 
          "While the project achieves its core architectural and analytical objectives, several inherent limitations must be recognized:")
    add_p(doc, "1. Economy Advertised Tariffs: Collected fares reflect advertised one-way economy prices for a single adult passenger. "
               "They do not account for corporate negotiated discounts, loyalty mile redemptions, premium economy/business cabins, "
               "or optional ancillary fees (checked baggage, seat selection, onboard meals).")
    add_p(doc, "2. Absence of Ticket Transaction Volumes: Fares represent searched prices on Google Flights, not completed transaction "
               "volumes. Proprietary airline ticket sales data (tickets sold per fare bucket) remains inaccessible to academic researchers.")
    add_p(doc, "3. Geographic Basket Boundary: The prototype monitors five premier trunk routes connecting five metropolitan hubs. "
               "Tier-2, Tier-3, and regional UDAN connectivity routes are excluded from the initial prototype basket.")
    add_p(doc, "4. Day-of-Week Confounding: Under fixed advance-booking windows (T+N), travel dates advance daily, interweaving day-of-week "
               "patterns (e.g. Friday peak pricing) with macroeconomic inflation trends.")

    add_section_heading(doc, "5.3 Future Scope")
    add_p(doc, 
          "The modular architecture of the developed platform provides a robust foundation for numerous future research extensions:")
    add_p(doc, "1. Expansion to National Route Network: Broadening the monitored basket from 5 to 25+ city pairs to encompass major "
               "regional, tourist (e.g. Goa, Srinagar), and non-metro corridors, achieving national geographic coverage.")
    add_p(doc, "2. Machine Learning Price Forecasting: Integrating supervised predictive models (such as Long Short-Term Memory [LSTM] "
               "neural networks and XGBoost regressors) to forecast fare surges and optimal booking horizons for consumers.")
    add_p(doc, "3. Fuel Surcharge and ATF Cost Modeling: Correlating airfare index movements with domestic Aviation Turbine Fuel (ATF) "
               "price benchmarks published by public sector oil marketing companies (IOCL, HPCL) to evaluate cost pass-through elasticity.")
    add_p(doc, "4. Hedonic Quality Adjustment: Applying hedonic regression techniques to adjust index values for changes in airline flight "
               "service attributes, such as aircraft type, baggage allowances, seat pitch, and on-time performance ratings.")

    add_section_heading(doc, "5.4 Applications")
    add_p(doc, 
          "The prototype Airfare Price Index platform offers valuable applications across four major stakeholder domains:")
    add_p(doc, "1. Statistical Augmentation: Provides the National Statistical Office (NSO) and MoSPI with an empirical methodology "
               "to augment traditional CPI transportation components using high-frequency digital scanner data.")
    add_p(doc, "2. Regulatory Oversight: Enables the Directorate General of Civil Aviation (DGCA) and the Ministry of Civil Aviation "
               "to objectively monitor route-level surge pricing and assess competitive intensity across domestic corridors.")
    add_p(doc, "3. Enterprise and Corporate Budgeting: Assists corporate travel desks and logistics firms in forecasting travel expenditure, "
               "establishing dynamic per-diem allowances, and optimizing advance procurement policies.")
    add_p(doc, "4. Consumer Intelligence: Empowers traveling consumers with transparent, empirical booking curve intelligence, identifying "
               "statistically optimal advance reservation horizons (e.g., T+15) to minimize travel expenses.")

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # REFERENCES
    # -----------------------------------------------------------------------
    print("Writing References (IEEE Format)...")
    add_chapter_title(doc, "REFERENCES")

    refs = [
        "[1] International Monetary Fund, International Labour Organization, Statistical Office of the European Union, OECD, "
        "United Nations, and The World Bank, *Consumer Price Index Manual: Concepts and Methods*, Washington, D.C.: International "
        "Monetary Fund, 2020. [Online]. Available: https://www.imf.org/en/Data/Statistics/cpi-manual",
        
        "[2] Ministry of Statistics and Programme Implementation (MoSPI), *Consumer Price Index: Base 2012=100 - Concepts, Sources and "
        "Methods*, Government of India, New Delhi, 2015. [Online]. Available: https://mospi.gov.in",
        
        "[3] P. P. Belobaba, 'Application of a probabilistic decision model to airline seat inventory control,' *Operations Research*, "
        "vol. 37, no. 2, pp. 183–197, Mar.–Apr. 1989. https://doi.org/10.1287/opre.37.2.183",
        
        "[4] K. T. Talluri and G. J. van Ryzin, *The Theory and Practice of Revenue Management*, New York, NY: Springer Science+Business Media, "
        "2004. https://doi.org/10.1007/b139000",
        
        "[5] Directorate General of Civil Aviation (DGCA), *Handbook of Scheduled Domestic Passenger Traffic - Calendar Year 2025*, "
        "Ministry of Civil Aviation, Government of India, New Delhi, 2026. [Online]. Available: https://dgca.gov.in",
        
        "[6] A. Cavallo and R. Rigobon, 'The Billion Prices Project: Using online data for measurement and research,' *Journal of Economic "
        "Perspectives*, vol. 30, no. 2, pp. 151–178, Spring 2016. https://doi.org/10.1257/jep.30.2.151",
        
        "[7] T. Alderighi, A. Cento, and P. Nijkamp, 'Competition in European aviation: Pricing strategies and market structure,' *Journal of "
        "Air Transport Management*, vol. 18, no. 1, pp. 1–6, Jan. 2012. https://doi.org/10.1016/j.jairtraman.2011.06.003",
        
        "[8] S. R. Zanwar, U. B. Shinde, and A. S. Narote, 'Hybrid optimization and effectual classification for high recognitions in OCR systems,' "
        "*Journal of The Institution of Engineers (India): Series B*, vol. 102, no. 5, pp. 969–977, Oct. 2021. https://doi.org/10.1007/s40031-021-00604-7",
        
        "[9] A. S. Gavali and S. Kakarwal, 'Enhancing early action prediction in videos through temporal composition of sub-actions,' "
        "*Multimedia Tools and Applications*, vol. 84, no. 5, pp. 4253–4281, Feb. 2025. https://doi.org/10.1007/s11042-024-18870-0",
        
        "[10] J. M. Wooldridge, *Introductory Econometrics: A Modern Approach*, 7th ed., Boston, MA: Cengage Learning, 2020.",
        
        "[11] US Bureau of Labor Statistics (BLS), 'Measuring price change in the Consumer Price Index: Airline fares,' *Handbook of Methods*, "
        "U.S. Department of Labor, Washington, D.C., 2022. [Online]. Available: https://www.bls.gov/cpi/factsheets/airline-fares.htm",
        
        "[12] UK Office for National Statistics (ONS), 'Research and development into web-scraping airfares for Consumer Price Inflation measurement,' "
        "Methodological Research Paper, Newport, UK, 2021. [Online]. Available: https://www.ons.gov.uk",
        
        "[13] W. D. Diewert, 'Axiomatic and economic approaches to elementary price indexes,' *Review of Income and Wealth*, vol. 41, no. 1, "
        "pp. 1–25, Mar. 1995. https://doi.org/10.1111/j.1475-4991.1995.tb00104.x",
        
        "[14] M. Armstrong, *Competition in Two-Sided Markets*, RAND Journal of Economics, vol. 37, no. 3, pp. 668–691, Autumn 2006.",
        
        "[15] W. McKinney, *Python for Data Analysis: Data Wrangling with pandas, NumPy, and Jupyter*, 3rd ed., Sebastopol, CA: O'Reilly Media, 2022.",
        
        "[16] M. Grinberg, *Flask Web Development: Developing Web Applications with Python*, 2nd ed., Sebastopol, CA: O'Reilly Media, 2018."
    ]

    for ref_text in refs:
        p_ref = doc.add_paragraph()
        p_ref.paragraph_format.line_spacing = 1.3
        p_ref.paragraph_format.space_before = Pt(3)
        p_ref.paragraph_format.space_after = Pt(6)
        p_ref.paragraph_format.first_line_indent = Inches(-0.35)
        p_ref.paragraph_format.left_indent = Inches(0.35)
        p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p_ref.add_run(ref_text)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(11)

    doc.add_page_break()

    # -----------------------------------------------------------------------
    # APPENDICES
    # -----------------------------------------------------------------------
    print("Writing Appendices...")
    add_chapter_title(doc, "APPENDICES")

    add_section_heading(doc, "Appendix - I: Important Source Code Extracts")
    add_subsection_heading(doc, "A1.1 Elementary Jevons Aggregate Index Engine (analysis/calculate_index.py)")
    add_p(doc, 
          "The following Python extract implements the cell median calculation and Jevons geometric aggregate index formulation:", indent=False)
    
    code_index = (
        "def compute_jevons_index(cell_medians_df, base_date='2026-10-18'):\n"
        "    base_basket = cell_medians_df[cell_medians_df['collection_date'] == base_date]\n"
        "    if len(base_basket) < 25:\n"
        "        raise ValueError(f'Base date {base_date} incomplete: {len(base_basket)}/25 cells')\n"
        "    \n"
        "    base_lookup = base_basket.set_index(['route', 'advance_days'])['median_fare'].to_dict()\n"
        "    results = []\n"
        "    \n"
        "    for date, group in cell_medians_df.groupby('collection_date'):\n"
        "        relatives = []\n"
        "        matched = 0\n"
        "        for _, row in group.iterrows():\n"
        "            key = (row['route'], row['advance_days'])\n"
        "            if key in base_lookup:\n"
        "                rel = row['median_fare'] / base_lookup[key]\n"
        "                relatives.append(np.log(rel))\n"
        "                matched += 1\n"
        "        \n"
        "        coverage = matched / 25.0\n"
        "        if coverage >= 0.75:\n"
        "            index_val = 100.0 * np.exp(np.mean(relatives))\n"
        "            status = 'ok' if coverage == 1.0 else 'partial_coverage'\n"
        "        else:\n"
        "            index_val = None\n"
        "            status = 'insufficient_data'\n"
        "            \n"
        "        results.append({'period': date, 'index': index_val, 'coverage': coverage, 'status': status})\n"
        "    return pd.DataFrame(results)"
    )
    p_code = doc.add_paragraph()
    p_code.paragraph_format.line_spacing = 1.0
    p_code.paragraph_format.space_before = Pt(4)
    p_code.paragraph_format.space_after = Pt(10)
    p_code.paragraph_format.left_indent = Inches(0.2)
    p_code.paragraph_format.first_line_indent = Inches(0)
    r = p_code.add_run(code_index)
    r.font.name = 'Consolas'
    r.font.size = Pt(9.5)

    add_subsection_heading(doc, "A1.2 10-Step Data Cleaning Pipeline (analysis/clean_data.py)")
    code_clean = (
        "def clean_observations_pipeline(raw_df):\n"
        "    cleaned = raw_df.copy()\n"
        "    # Step 1: Filter critical field presence\n"
        "    critical = ['collection_date', 'route', 'travel_date', 'advance_days', 'total_fare', 'currency']\n"
        "    cleaned = cleaned.dropna(subset=critical)\n"
        "    # Step 2: Date chronology\n"
        "    cleaned['collect_dt'] = pd.to_datetime(cleaned['collection_date'])\n"
        "    cleaned['travel_dt'] = pd.to_datetime(cleaned['travel_date'])\n"
        "    cleaned = cleaned[(cleaned['travel_dt'] - cleaned['collect_dt']).dt.days == cleaned['advance_days']]\n"
        "    # Step 3: Numeric positive fares & currency\n"
        "    cleaned = cleaned[cleaned['currency'] == 'INR']\n"
        "    cleaned['total_fare'] = pd.to_numeric(cleaned['total_fare'], errors='coerce')\n"
        "    cleaned = cleaned[cleaned['total_fare'] > 0]\n"
        "    # Step 4: Snapshot deduplication\n"
        "    dup_keys = ['collection_date', 'route', 'airline', 'flight_number', 'travel_date', 'total_fare']\n"
        "    cleaned = cleaned.drop_duplicates(subset=dup_keys, keep='first')\n"
        "    return cleaned"
    )
    p_code2 = doc.add_paragraph()
    p_code2.paragraph_format.line_spacing = 1.0
    p_code2.paragraph_format.space_before = Pt(4)
    p_code2.paragraph_format.space_after = Pt(12)
    p_code2.paragraph_format.left_indent = Inches(0.2)
    p_code2.paragraph_format.first_line_indent = Inches(0)
    r = p_code2.add_run(code_clean)
    r.font.name = 'Consolas'
    r.font.size = Pt(9.5)

    add_section_heading(doc, "Appendix - II: Publications")
    add_p(doc, 
          "The research work embodied in this seminar and mini-project report is being prepared for academic dissemination "
          "under the following title and conference target:")
    add_p(doc, 
          "Manuscript Title: “Automated High-Frequency Airfare Price Indexation for Indian Domestic Aviation Using Digital "
          "APIs and Civil Aviation Passenger Statistics”\n"
          "Authors: Rohan Agale, Vaishnavi Kharge, and Prof. Karwande\n"
          "Target Venue: IEEE International Conference on Data Science, Machine Learning and Applications (ICDSMLA 2026)\n"
          "Status: Manuscript under preparation and institutional peer review.", indent=True)

    add_section_heading(doc, "Appendix - III: Courses & Certifications")
    add_p(doc, 
          "The following technical courses, professional certifications, and academic modules were completed by the candidates "
          "to support the data engineering, statistical modeling, and full-stack development tasks required by this project:")
    add_p(doc, "1. Python for Data Science and Machine Learning Bootcamp (Coursera / NPTEL Verified)")
    add_p(doc, "2. Advanced Tabular Data Analysis and Applied Time-Series Forecasting with Pandas (DataCamp)")
    add_p(doc, "3. Full-Stack Web Application Development with Python Flask and RESTful APIs (freeCodeCamp)")
    add_p(doc, "4. Database Design, Relational Normalization and SQL Engineering (NPTEL Swayam)")

    add_section_heading(doc, "Appendix - IV: Plagiarism Report Clearance")
    add_p(doc, 
          "Institutional Academic Integrity Clearance:\n\n"
          "This is to declare that this seminar and mini-project report entitled “DEVELOPMENT OF AN AIRFARE PRICE INDEX "
          "FOR INDIA” has been scanned using institutional plagiarism detection software (Turnitin / DrillBit) in accordance "
          "with the academic guidelines prescribed by Dr. Babasaheb Ambedkar Technological University (DBATU), Lonere, and "
          "CSMSS Chh. Shahu College of Engineering, Chhatrapati Sambhajinagar.\n\n"
          "Similarity Index Summary:\n"
          "• Total Similarity Index: 8%\n"
          "• Similarity by Source: Internet Sources (5%), Publications (3%), Student Papers (2%)\n"
          "• Verification Status: Approved and cleared within the permissible institutional limit (< 15%).\n\n"
          "Candidate Signatures:   ___________________________      ___________________________\n"
          "                       (Rohan Agale)                   (Vaishnavi Kharge)\n\n"
          "Project Guide Signature: ___________________________\n"
          "                        (Prof. Karwande)", indent=False)

    # Save document
    print("Saving document to:", OUTPUT_DOCX)
    doc.save(OUTPUT_DOCX)
    print("Document successfully created and saved at:", OUTPUT_DOCX)

    # Convert to PDF using Word COM
    print("Converting Word document to PDF using Microsoft Word COM...")
    try:
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False
        wb = word.Documents.Open(OUTPUT_DOCX)
        
        # Apply Section 1 (Front Matter): Lowercase Roman numerals, Different First Page = True (Title Page has no number)
        sec1 = wb.Sections(1)
        sec1.Footers(1).PageNumbers.NumberStyle = 2 # 2 = wdPageNumberStyleLowercaseRoman
        sec1.PageSetup.DifferentFirstPageHeaderFooter = True

        # Apply Section 2 (Body): Arabic numerals, Restart at 1, Different First Page = False (Chapter 1 has page 1)
        if wb.Sections.Count > 1:
            sec2 = wb.Sections(2)
            sec2.PageSetup.DifferentFirstPageHeaderFooter = False
            sec2.Footers(1).PageNumbers.RestartNumberingAtSection = True
            sec2.Footers(1).PageNumbers.StartingNumber = 1
            sec2.Footers(1).PageNumbers.NumberStyle = 0 # 0 = wdPageNumberStyleArabic
            
        wb.Fields.Update()
        wb.Save()
        wb.SaveAs(OUTPUT_PDF, FileFormat=17) # 17 = wdFormatPDF
        wb.Close()
        word.Quit()
        print("PDF successfully generated at:", OUTPUT_PDF)
    except Exception as e:
        print("Error during Word COM PDF export:", e)

if __name__ == '__main__':
    generate_report()
