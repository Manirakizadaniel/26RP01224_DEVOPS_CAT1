import os
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPORT_DIR = Path(__file__).resolve().parent
WORKSPACE_DIR = REPORT_DIR.parent
SOURCE = REPORT_DIR / "REPORT.md"
registration = os.getenv("REGISTRATION_NUMBER", "DRAFT").strip()
if not re.fullmatch(r"[A-Za-z0-9-]+", registration):
    raise SystemExit("REGISTRATION_NUMBER may contain only letters, digits, and hyphens.")
OUTPUT = REPORT_DIR / f"{registration}_CAT1.pdf"

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Mono", str(FONT_DIR / "DejaVuSansMono.ttf")))

base = getSampleStyleSheet()
styles = {
    "title": ParagraphStyle(
        "ReportTitle",
        parent=base["Title"],
        fontName="DejaVu-Bold",
        fontSize=20,
        leading=25,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#174b35"),
        spaceAfter=14,
    ),
    "h1": ParagraphStyle(
        "Section",
        parent=base["Heading1"],
        fontName="DejaVu-Bold",
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#174b35"),
        spaceBefore=13,
        spaceAfter=7,
        keepWithNext=True,
    ),
    "h2": ParagraphStyle(
        "Subsection",
        parent=base["Heading2"],
        fontName="DejaVu-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#28523d"),
        spaceBefore=8,
        spaceAfter=5,
        keepWithNext=True,
    ),
    "body": ParagraphStyle(
        "BodyText",
        parent=base["BodyText"],
        fontName="DejaVu",
        fontSize=9,
        leading=13,
        alignment=TA_LEFT,
        spaceAfter=6,
    ),
    "bullet": ParagraphStyle(
        "Bullet",
        parent=base["BodyText"],
        fontName="DejaVu",
        fontSize=9,
        leading=12,
        leftIndent=13,
        firstLineIndent=-9,
        spaceAfter=3,
    ),
    "code": ParagraphStyle(
        "Code",
        fontName="DejaVu-Mono",
        fontSize=7,
        leading=9,
        backColor=colors.HexColor("#f1f4f2"),
        borderColor=colors.HexColor("#dce5de"),
        borderWidth=0.5,
        borderPadding=6,
        spaceBefore=3,
        spaceAfter=8,
    ),
    "caption": ParagraphStyle(
        "Caption",
        parent=base["BodyText"],
        fontName="DejaVu",
        fontSize=8,
        leading=11,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#52635b"),
        spaceAfter=8,
    ),
    "quote": ParagraphStyle(
        "Callout",
        parent=base["BodyText"],
        fontName="DejaVu",
        fontSize=8.5,
        leading=12,
        backColor=colors.HexColor("#fff6e8"),
        borderColor=colors.HexColor("#e2b45f"),
        borderWidth=0.6,
        borderPadding=7,
        spaceBefore=3,
        spaceAfter=8,
    ),
    "table": ParagraphStyle(
        "TableCell",
        parent=base["BodyText"],
        fontName="DejaVu",
        fontSize=7.5,
        leading=10,
        spaceAfter=0,
    ),
    "table_header": ParagraphStyle(
        "TableHeader",
        parent=base["BodyText"],
        fontName="DejaVu-Bold",
        fontSize=7.5,
        leading=10,
        textColor=colors.white,
        spaceAfter=0,
    ),
}


def inline_markup(text):
    text = escape(text)
    text = re.sub(
        r"`([^`]+)`",
        r'<font name="DejaVu-Mono" size="8">\1</font>',
        text,
    )
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return text


def parse_report(markdown):
    story = []
    lines = markdown.splitlines()
    index = 0
    available_width = A4[0] - 34 * mm
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue

        if stripped.startswith("```"):
            index += 1
            code_lines = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            index += 1
            code = escape("\n".join(code_lines))
            story.append(Preformatted(code, styles["code"], maxLineLength=100))
            continue

        image_match = re.fullmatch(r"!\[(.*?)\]\((.*?)\)", stripped)
        if image_match:
            image_path = (REPORT_DIR / image_match[2]).resolve()
            if not image_path.is_relative_to(WORKSPACE_DIR) or not image_path.is_file():
                raise SystemExit(f"Required report screenshot is missing: {image_match[2]}")
            image = Image(str(image_path))
            image._restrictSize(available_width, 210 * mm)
            story.append(KeepTogether([image, Paragraph(inline_markup(image_match[1]), styles["caption"])]))
            index += 1
            continue

        if stripped.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                row = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"[-: ]+", cell or " ") for cell in row):
                    rows.append(row)
                index += 1
            if rows:
                column_count = max(len(row) for row in rows)
                table_data = []
                for row_index, row in enumerate(rows):
                    style = styles["table_header"] if row_index == 0 else styles["table"]
                    padded = row + [""] * (column_count - len(row))
                    table_data.append([Paragraph(inline_markup(cell), style) for cell in padded])
                table = Table(
                    table_data,
                    colWidths=[available_width / column_count] * column_count,
                    repeatRows=1,
                    hAlign="LEFT",
                )
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#28523d")),
                            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfd9d2")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 5),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ]
                    )
                )
                story.extend([table, Spacer(1, 7)])
            continue

        if stripped.startswith("# "):
            story.append(Paragraph(inline_markup(stripped[2:]), styles["title"]))
            index += 1
            continue
        if stripped.startswith("## "):
            story.append(Paragraph(inline_markup(stripped[3:]), styles["h1"]))
            index += 1
            continue
        if stripped.startswith("### "):
            story.append(Paragraph(inline_markup(stripped[4:]), styles["h2"]))
            index += 1
            continue
        if stripped.startswith("> "):
            story.append(Paragraph(inline_markup(stripped[2:]), styles["quote"]))
            index += 1
            continue
        if stripped.startswith("- "):
            story.append(Paragraph("• " + inline_markup(stripped[2:]), styles["bullet"]))
            index += 1
            continue
        numbered = re.match(r"^\d+\.\s+(.*)$", stripped)
        if numbered:
            story.append(Paragraph(inline_markup(stripped), styles["bullet"]))
            index += 1
            continue

        paragraph = [stripped]
        index += 1
        while index < len(lines):
            next_line = lines[index].strip()
            if (
                not next_line
                or next_line.startswith(("#", "```", "|", "> ", "- ", "!["))
                or re.match(r"^\d+\.\s+", next_line)
            ):
                break
            paragraph.append(next_line)
            index += 1
        story.append(Paragraph(inline_markup(" ".join(paragraph)), styles["body"]))

    return story


def add_page_number(canvas, document):
    canvas.saveState()
    canvas.setFont("DejaVu", 7)
    canvas.setFillColor(colors.HexColor("#61736b"))
    canvas.drawString(17 * mm, 10 * mm, "DevOps Practical Project – CAT 1")
    canvas.drawRightString(A4[0] - 17 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()


def main():
    document = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        rightMargin=17 * mm,
        leftMargin=17 * mm,
        topMargin=16 * mm,
        bottomMargin=17 * mm,
        title="DevOps Practical Project Report",
        author="MANIRAKIZA Daniel",
    )
    document.build(parse_report(SOURCE.read_text()), onFirstPage=add_page_number, onLaterPages=add_page_number)
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    main()
