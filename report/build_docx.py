import re
from pathlib import Path
from xml.sax.saxutils import unescape

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

REPORT_DIR = Path(__file__).resolve().parent
WORKSPACE_DIR = REPORT_DIR.parent
SOURCE = REPORT_DIR / "REPORT.md"
OUTPUT = REPORT_DIR / "26RP01224_CAT1.docx"
IMAGE = re.compile(r"!\[(.*?)\]\((.*?)\)")


def plain_text(text):
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    return unescape(text)


def set_cell_shading(cell, color):
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), color)
    properties.append(shading)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("DevOps Practical Project Report · 26RP01224 · Page ")
    run.font.size = Pt(8)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)


def add_picture(document, alt_text, relative_path):
    image_path = (REPORT_DIR / relative_path).resolve()
    if not image_path.is_relative_to(WORKSPACE_DIR) or not image_path.is_file():
        raise SystemExit(f"Required report screenshot is missing: {relative_path}")
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    picture = paragraph.add_run().add_picture(str(image_path), width=Inches(6.0))
    max_height = Inches(6.4)
    if picture.height > max_height:
        ratio = max_height / picture.height
        picture.width = int(picture.width * ratio)
        picture.height = int(picture.height * ratio)
    paragraph.paragraph_format.keep_with_next = True
    caption = document.add_paragraph(plain_text(alt_text))
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.keep_together = True
    for run in caption.runs:
        run.italic = True
        run.font.size = Pt(8)


def add_markdown_table(document, rows):
    table = document.add_table(rows=1, cols=max(map(len, rows)))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for row_index, cells in enumerate(rows):
        target = table.rows[0].cells if row_index == 0 else table.add_row().cells
        for column, cell in enumerate(target):
            value = plain_text(cells[column]) if column < len(cells) else ""
            cell.text = value
            if row_index == 0:
                set_cell_shading(cell, "1E3A8A")
                for run in cell.paragraphs[0].runs:
                    run.bold = True
                    run.font.color.rgb = RGBColor(255, 255, 255)
                    run.font.size = Pt(8)
            else:
                for run in cell.paragraphs[0].runs:
                    run.font.size = Pt(8)
    document.add_paragraph()


def build():
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.72)
    section.right_margin = Inches(0.72)
    add_page_number(section.footer.paragraphs[0])

    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(9)
    normal.paragraph_format.space_after = Pt(5)
    for style_name, size in (("Title", 22), ("Heading 1", 15), ("Heading 2", 12)):
        style = document.styles[style_name]
        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(30, 58, 138)
        style.font.bold = True

    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    index = 0
    in_code = False
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            index += 1
            continue
        if stripped.startswith("```"):
            in_code = not in_code
            index += 1
            continue
        if in_code:
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.left_indent = Inches(0.2)
            paragraph.paragraph_format.space_after = Pt(0)
            run = paragraph.add_run(lines[index])
            run.font.name = "Consolas"
            run.font.size = Pt(7.5)
            index += 1
            continue

        image_match = IMAGE.fullmatch(stripped)
        if image_match:
            add_picture(document, image_match[1], image_match[2])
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
                add_markdown_table(document, rows)
            continue

        heading = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if heading:
            level = len(heading[1])
            paragraph = document.add_paragraph(
                plain_text(heading[2]), style="Title" if level == 1 else f"Heading {level - 1}"
            )
            if level == 1:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            index += 1
            continue

        if stripped.startswith("> "):
            paragraph = document.add_paragraph(plain_text(stripped[2:]), style="Quote")
            index += 1
            continue
        if stripped.startswith("- "):
            document.add_paragraph(plain_text(stripped[2]), style="List Bullet")
            index += 1
            continue
        if re.match(r"^\d+\.\s+", stripped):
            document.add_paragraph(plain_text(re.sub(r"^\d+\.\s+", "", stripped)), style="List Number")
            index += 1
            continue

        paragraph = document.add_paragraph(plain_text(stripped))
        paragraph.paragraph_format.widow_control = True
        index += 1

    document.core_properties.title = "DevOps Practical Project Report"
    document.core_properties.author = "MANIRAKIZA Daniel"
    document.save(OUTPUT)
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    build()
