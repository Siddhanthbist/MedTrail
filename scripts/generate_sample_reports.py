"""
MedTrail synthetic report generator.

Creates three fictional lab reports for one fictional patient (2021, 2023, 2025),
each from a different "lab" with its own layout, test names, units, and reference
ranges. Also writes a ground-truth CSV so extraction accuracy can be measured later.

All names, labs, and values are fictional. No real patient data is used.

Usage:
    python generate_sample_reports.py
Output:
    sample_reports/*.pdf
    ground_truth_measurements.csv   (all rows)
    sample_measurements.csv         (header + first 5 rows)
"""
import csv
import os
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(OUT_DIR, "sample_reports")
os.makedirs(PDF_DIR, exist_ok=True)

PATIENT = {"patient_id": "P001", "name": "Jordan Sample",
           "dob": "1990-04-12", "sex": "F"}

# ---------------------------------------------------------------------------
# Canonical test dictionary: canonical name -> (canonical unit, {unit: factor to canonical})
# ---------------------------------------------------------------------------
CANON = {
    "Hemoglobin": ("g/dL", {"g/dL": 1.0, "g/L": 0.1}),
    "Fasting Glucose": ("mg/dL", {"mg/dL": 1.0, "mmol/L": 18.016}),
    "Total Cholesterol": ("mg/dL", {"mg/dL": 1.0, "mmol/L": 38.67}),
    "LDL Cholesterol": ("mg/dL", {"mg/dL": 1.0, "mmol/L": 38.67}),
    "HDL Cholesterol": ("mg/dL", {"mg/dL": 1.0, "mmol/L": 38.67}),
    "Triglycerides": ("mg/dL", {"mg/dL": 1.0, "mmol/L": 88.57}),
    "Vitamin D (25-OH)": ("ng/mL", {"ng/mL": 1.0, "nmol/L": 0.4006}),
    "Creatinine": ("mg/dL", {"mg/dL": 1.0, "umol/L": 0.011312}),
    "TSH": ("mIU/L", {"mIU/L": 1.0}),
    "HbA1c": ("%", {"%": 1.0}),
}
TEST_ORDER = list(CANON.keys())

SYNONYMS = {
    "Hemoglobin": ["Hemoglobin", "Hb"],
    "Fasting Glucose": ["Glucose, Fasting", "Glucose (fasting)", "Fasting Glucose"],
    "Total Cholesterol": ["Total Cholesterol", "Cholesterol, Total", "Cholesterol (Total)"],
    "LDL Cholesterol": ["LDL Cholesterol", "LDL-C", "LDL Cholesterol (calc)"],
    "HDL Cholesterol": ["HDL Cholesterol", "HDL-C"],
    "Triglycerides": ["Triglycerides"],
    "Vitamin D (25-OH)": ["Vitamin D, 25-OH", "25-Hydroxy Vitamin D", "Vitamin D (25-Hydroxy)"],
    "Creatinine": ["Creatinine"],
    "TSH": ["TSH"],
    "HbA1c": ["Hemoglobin A1c", "HbA1c"],
}
NAME_TO_CANON = {s.lower(): c for c, ss in SYNONYMS.items() for s in ss}

# ---------------------------------------------------------------------------
# Report content: (section, raw name, value, unit, range string, page)
# ---------------------------------------------------------------------------
REPORTS = [
    {"id": "R001", "file": "lab_a_2021-03-15.pdf", "lab": "Northside Diagnostics",
     "date": "2021-03-15", "layout": "A", "rows": [
        ("Hematology", "Hemoglobin", 13.1, "g/dL", "12.0 - 15.5", 1),
        ("Chemistry", "Glucose, Fasting", 98, "mg/dL", "70 - 99", 1),
        ("Chemistry", "Creatinine", 0.9, "mg/dL", "0.6 - 1.1", 1),
        ("Lipid Panel", "Total Cholesterol", 214, "mg/dL", "<200", 1),
        ("Lipid Panel", "LDL Cholesterol", 138, "mg/dL", "<100", 1),
        ("Lipid Panel", "HDL Cholesterol", 52, "mg/dL", ">40", 1),
        ("Lipid Panel", "Triglycerides", 120, "mg/dL", "<150", 1),
        ("Vitamins", "Vitamin D, 25-OH", 22, "ng/mL", "30 - 100", 1),
        ("Endocrine", "TSH", 2.1, "mIU/L", "0.4 - 4.0", 1)]},
    {"id": "R002", "file": "lab_b_2023-06-02.pdf", "lab": "Riverbend Clinical Laboratory",
     "date": "2023-06-02", "layout": "B", "rows": [
        ("Haematology", "Hb", 128, "g/L", "120-155", 1),
        ("Biochemistry", "Glucose (fasting)", 5.4, "mmol/L", "3.9-5.5", 1),
        ("Biochemistry", "Creatinine", 82, "umol/L", "53-97", 1),
        ("Lipids", "Cholesterol, Total", 5.3, "mmol/L", "<5.2", 1),
        ("Lipids", "LDL-C", 3.3, "mmol/L", "<2.6", 1),
        ("Lipids", "HDL-C", 1.4, "mmol/L", ">1.0", 1),
        ("Lipids", "Triglycerides", 1.4, "mmol/L", "<1.7", 1),
        ("Vitamins", "25-Hydroxy Vitamin D", 58, "nmol/L", "75-250", 1),
        ("Endocrine", "TSH", 2.6, "mIU/L", "0.4-4.0", 1)]},
    {"id": "R003", "file": "lab_c_2025-02-20.pdf", "lab": "Summit Health Labs",
     "date": "2025-02-20", "layout": "C", "rows": [
        ("Complete Blood Count", "Hemoglobin", 13.4, "g/dL", "12.0 \u2013 15.5", 1),
        ("Metabolic Panel", "Fasting Glucose", 101, "mg/dL", "70 \u2013 99", 1),
        ("Metabolic Panel", "Creatinine", 0.9, "mg/dL", "0.6 \u2013 1.1", 1),
        ("Metabolic Panel", "Hemoglobin A1c", 5.6, "%", "<5.7", 1),
        ("Lipid Panel", "Cholesterol (Total)", 198, "mg/dL", "<200", 2),
        ("Lipid Panel", "LDL Cholesterol (calc)", 112, "mg/dL", "<100", 2),
        ("Lipid Panel", "HDL Cholesterol", 55, "mg/dL", ">40", 2),
        ("Lipid Panel", "Triglycerides", 105, "mg/dL", "<150", 2),
        ("Thyroid and Vitamins", "TSH", 2.4, "mIU/L", "0.4 \u2013 4.0", 2),
        ("Thyroid and Vitamins", "Vitamin D (25-Hydroxy)", 31, "ng/mL", "30 \u2013 100", 2)]},
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def parse_range(text):
    """Return (low, high) from strings like '12.0 - 15.5', '<200', '>40'."""
    t = text.replace("\u2013", "-").strip()
    if t.startswith("<"):
        return None, float(t[1:])
    if t.startswith(">"):
        return float(t[1:]), None
    lo, hi = re.split(r"\s*-\s*", t)
    return float(lo), float(hi)


def status_for(value, lo, hi):
    if lo is not None and value < lo:
        return "low"
    if hi is not None and value >= hi and (lo is None):
        return "high"          # '<200' style ranges: 200 itself is not desirable
    if hi is not None and value > hi:
        return "high"
    return "normal"


def raw_flag(layout, status):
    if layout == "C":
        return {"high": "HIGH", "low": "LOW", "normal": "Normal"}[status]
    return {"high": "H", "low": "L", "normal": ""}[status]


def fmt(v):
    return f"{v:g}" if isinstance(v, float) else str(v)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.grey)
    canvas.drawString(0.75 * inch, 0.5 * inch,
                      "SYNTHETIC SAMPLE REPORT - generated for a course project - not real patient data")
    canvas.drawRightString(7.75 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Title"], fontSize=18, alignment=0, spaceAfter=2)
SMALL = ParagraphStyle("SMALL", parent=styles["Normal"], fontSize=8.5, leading=11)
NORMAL = ParagraphStyle("N", parent=styles["Normal"], fontSize=9.5, leading=12)


def demographics(rep, style="grid"):
    d = [["Patient:", PATIENT["name"], "Patient ID:", PATIENT["patient_id"]],
         ["Date of birth:", PATIENT["dob"], "Sex:", PATIENT["sex"]],
         ["Collected:", rep["date"], "Ordering physician:", "Dr. A. Example"]]
    t = Table(d, colWidths=[1.0 * inch, 2.4 * inch, 1.4 * inch, 2.0 * inch])
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9),
                           ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                           ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                           ("TOPPADDING", (0, 0), (-1, -1), 2)]))
    return t


# ---------------------------------------------------------------------------
# Layout A: gridded table, US units
# ---------------------------------------------------------------------------
def build_a(rep, path):
    doc = SimpleDocTemplate(path, pagesize=letter, leftMargin=0.75 * inch,
                            rightMargin=0.75 * inch, topMargin=0.7 * inch, bottomMargin=0.8 * inch)
    story = [Paragraph(rep["lab"].upper(), H1),
             Paragraph("100 Example Street, Springfield (fictional) | Phone 555-0100", SMALL),
             Spacer(1, 10), Paragraph("<b>LABORATORY REPORT</b>", NORMAL), Spacer(1, 4),
             demographics(rep), Spacer(1, 12)]
    data = [["Test Name", "Result", "Units", "Reference Range", "Flag"]]
    sec_rows, last = [], None
    for sec, name, val, unit, rng, page in rep["rows"]:
        if sec != last:
            data.append([sec.upper(), "", "", "", ""])
            sec_rows.append(len(data) - 1)
            last = sec
        lo, hi = parse_range(rng)
        data.append([name, fmt(val), unit, rng, raw_flag("A", status_for(val, lo, hi))])
    t = Table(data, colWidths=[2.3 * inch, 0.9 * inch, 0.9 * inch, 1.6 * inch, 0.6 * inch])
    st = [("GRID", (0, 0), (-1, -1), 0.5, colors.black),
          ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
          ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
          ("FONTSIZE", (0, 0), (-1, -1), 9),
          ("ALIGN", (1, 0), (-1, -1), "CENTER")]
    for r in sec_rows:
        st += [("SPAN", (0, r), (-1, r)), ("BACKGROUND", (0, r), (-1, r), colors.whitesmoke),
               ("FONTNAME", (0, r), (-1, r), "Helvetica-Bold"), ("ALIGN", (0, r), (-1, r), "LEFT")]
    t.setStyle(TableStyle(st))
    story += [t, Spacer(1, 10),
              Paragraph("H = above reference range, L = below reference range. "
                        "Reference ranges are specific to this laboratory.", SMALL)]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


# ---------------------------------------------------------------------------
# Layout B: no grid lines, SI units, abbreviated names
# ---------------------------------------------------------------------------
def build_b(rep, path):
    doc = SimpleDocTemplate(path, pagesize=letter, leftMargin=0.75 * inch,
                            rightMargin=0.75 * inch, topMargin=0.7 * inch, bottomMargin=0.8 * inch)
    story = [Paragraph(rep["lab"], H1),
             Paragraph("Patient Results Summary | 22 Sample Avenue, Riverbend (fictional)", SMALL),
             Spacer(1, 10), demographics(rep), Spacer(1, 12)]
    data = [["Investigation", "Result", "Unit", "Ref. Range", "Flag"]]
    sec_rows, last = [], None
    for sec, name, val, unit, rng, page in rep["rows"]:
        if sec != last:
            data.append([sec, "", "", "", ""])
            sec_rows.append(len(data) - 1)
            last = sec
        lo, hi = parse_range(rng)
        data.append([name, fmt(val), unit, rng, raw_flag("B", status_for(val, lo, hi))])
    t = Table(data, colWidths=[2.4 * inch, 0.9 * inch, 1.0 * inch, 1.3 * inch, 0.6 * inch])
    st = [("FONTSIZE", (0, 0), (-1, -1), 9.5),
          ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
          ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
          ("ALIGN", (1, 0), (-1, -1), "LEFT")]
    for r in sec_rows:
        st += [("FONTNAME", (0, r), (-1, r), "Helvetica-BoldOblique"),
               ("TEXTCOLOR", (0, r), (-1, r), colors.HexColor("#444444")),
               ("TOPPADDING", (0, r), (-1, r), 8)]
    t.setStyle(TableStyle(st))
    story += [t, Spacer(1, 12),
              Paragraph("Flags: H = high, L = low. Units follow SI conventions. "
                        "Results apply only to the sample collected on the date shown.", SMALL)]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


# ---------------------------------------------------------------------------
# Layout C: units inside the value, horizontal rules, spans two pages
# ---------------------------------------------------------------------------
def build_c(rep, path):
    doc = SimpleDocTemplate(path, pagesize=letter, leftMargin=0.75 * inch,
                            rightMargin=0.75 * inch, topMargin=0.7 * inch, bottomMargin=0.8 * inch)
    story = [Paragraph(rep["lab"], H1),
             Paragraph("Comprehensive Wellness Panel | 8 Example Plaza, Summit (fictional)", SMALL),
             Spacer(1, 10), demographics(rep), Spacer(1, 12)]

    def block(sec, rows):
        data = [[sec, "Value", "Reference Interval", "Status"]]
        for name, val, unit, rng in rows:
            lo, hi = parse_range(rng)
            data.append([name, f"{fmt(val)} {unit}", rng, raw_flag("C", status_for(val, lo, hi))])
        t = Table(data, colWidths=[2.6 * inch, 1.3 * inch, 1.7 * inch, 1.0 * inch])
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9.5),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1f4e79")),
                               ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                               ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#1f4e79"))]))
        return t

    pages = {}
    for sec, name, val, unit, rng, page in rep["rows"]:
        pages.setdefault(page, {}).setdefault(sec, []).append((name, val, unit, rng))
    for p in sorted(pages):
        if p > 1:
            story.append(PageBreak())
        for sec, rows in pages[p].items():
            story += [block(sec, rows), Spacer(1, 12)]
    story += [Paragraph("Interpretive comments: values flagged HIGH or LOW fall outside the "
                        "interval printed for this laboratory. Discuss results with your clinician.", SMALL)]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


BUILDERS = {"A": build_a, "B": build_b, "C": build_c}


# ---------------------------------------------------------------------------
# Ground truth
# ---------------------------------------------------------------------------
FIELDS = ["measurement_id", "patient_id", "report_id", "source_file", "page_number",
          "report_date", "lab_name", "raw_test_name", "raw_value", "raw_unit",
          "raw_reference_range", "raw_flag", "canonical_test", "canonical_value",
          "canonical_unit", "ref_low", "ref_high", "status", "confidence", "needs_review"]


def ground_truth():
    rows, n = [], 0
    for rep in REPORTS:
        for sec, name, val, unit, rng, page in rep["rows"]:
            n += 1
            canon = NAME_TO_CANON[name.lower()]
            cunit, factors = CANON[canon]
            f = factors[unit]
            lo, hi = parse_range(rng)
            status = status_for(val, lo, hi)
            rows.append({
                "measurement_id": f"M{n:04d}", "patient_id": PATIENT["patient_id"],
                "report_id": rep["id"], "source_file": rep["file"], "page_number": page,
                "report_date": rep["date"], "lab_name": rep["lab"],
                "raw_test_name": name, "raw_value": fmt(val), "raw_unit": unit,
                "raw_reference_range": rng.replace("\u2013", "-"),
                "raw_flag": raw_flag(rep["layout"], status),
                "canonical_test": canon, "canonical_value": round(val * f, 2),
                "canonical_unit": cunit,
                "ref_low": "" if lo is None else round(lo * f, 2),
                "ref_high": "" if hi is None else round(hi * f, 2),
                "status": status, "confidence": 0.98, "needs_review": "false"})
    rows.sort(key=lambda r: (TEST_ORDER.index(r["canonical_test"]), r["report_date"]))
    return rows


if __name__ == "__main__":
    for rep in REPORTS:
        BUILDERS[rep["layout"]](rep, os.path.join(PDF_DIR, rep["file"]))
    rows = ground_truth()
    for name, subset in (("ground_truth_measurements.csv", rows),
                         ("sample_measurements.csv", rows[:5])):
        with open(os.path.join(OUT_DIR, name), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(subset)
    print(f"Wrote {len(REPORTS)} PDFs and {len(rows)} ground-truth rows.")