from io import BytesIO

from docx import Document

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
)
from reportlab.lib.styles import getSampleStyleSheet


def create_docx(answer: str) -> bytes:

    document = Document()

    document.add_heading(
        "Smart Learning Assistant - Answer",
        level=1
    )

    for line in answer.splitlines():

        document.add_paragraph(line)


    output = BytesIO()

    document.save(output)

    output.seek(0)

    return output.read()


def create_pdf(answer: str) -> bytes:

    output = BytesIO()

    pdf = SimpleDocTemplate(
        output,
        pagesize=A4
    )

    styles = getSampleStyleSheet()

    story = [
        Paragraph(
            "Smart Learning Assistant - Answer",
            styles["Title"]
        ),
        Spacer(1, 12),
    ]


    for line in answer.splitlines():

        safe_line = (
            line.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
        )

        if safe_line.strip():

            story.append(
                Paragraph(
                    safe_line,
                    styles["BodyText"]
                )
            )

            story.append(
                Spacer(1, 6)
            )

        else:

            story.append(
                Spacer(1, 6)
            )


    pdf.build(story)

    output.seek(0)

    return output.read()