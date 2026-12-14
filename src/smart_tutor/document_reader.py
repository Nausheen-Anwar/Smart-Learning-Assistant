from io import BytesIO

from pypdf import PdfReader
from pptx import Presentation
from docx import Document
from openpyxl import load_workbook


# -----------------------------------------
# PDF READER
# -----------------------------------------

def read_pdf(file):

    pdf = PdfReader(BytesIO(file.getvalue()))

    text = f"\n[Document: {file.name}]\n"

    for page_number, page in enumerate(pdf.pages, start=1):

        page_text = page.extract_text() or ""

        text += (
            f"\n[Page {page_number}]\n"
            f"{page_text}\n"
        )

    return text


# -----------------------------------------
# POWERPOINT READER
# -----------------------------------------

def read_ppt(file):

    presentation = Presentation(BytesIO(file.getvalue()))

    text = f"\n[Presentation: {file.name}]\n"

    for slide_number, slide in enumerate(
        presentation.slides, start=1
    ):

        slide_title = ""

        if slide.shapes.title:
            slide_title = slide.shapes.title.text.strip()

        text += f"\n[Slide {slide_number}]"

        if slide_title:
            text += f" [Title: {slide_title}]"

        text += "\n"

        for shape in slide.shapes:

            if hasattr(shape, "text") and shape.text.strip():

                if shape == slide.shapes.title:
                    continue

                text += shape.text + "\n"

    return text


# -----------------------------------------
# WORD READER
# -----------------------------------------

def read_docx(file):

    document = Document(BytesIO(file.getvalue()))

    text = f"\n[Document: {file.name}]\n"

    for index, paragraph in enumerate(
        document.paragraphs, start=1
    ):

        if paragraph.text.strip():

            text += (
                f"\n[Paragraph {index}]\n"
                f"{paragraph.text}\n"
            )

    for table_number, table in enumerate(
        document.tables, start=1
    ):

        text += f"\n[Table {table_number}]\n"

        for row_number, row in enumerate(
            table.rows, start=1
        ):

            text += (
                f"[Row {row_number}] "
                + " | ".join(cell.text for cell in row.cells)
                + "\n"
            )

    return text


# -----------------------------------------
# TEXT FILE READER
# -----------------------------------------

def read_txt(file):

    content = file.getvalue().decode(
        "utf-8",
        errors="replace"
    )

    text = f"\n[Document: {file.name}]\n"

    for line_number, line in enumerate(
        content.splitlines(), start=1
    ):

        text += f"[Line {line_number}] {line}\n"

    return text


# -----------------------------------------
# EXCEL READER
# -----------------------------------------

def read_excel(file):

    workbook = load_workbook(
        BytesIO(file.getvalue()),
        read_only=True,
        data_only=True
    )

    text = f"\n[Workbook: {file.name}]\n"

    for sheet in workbook.worksheets:

        text += f"\n[Sheet: {sheet.title}]\n"

        for row_number, row in enumerate(
            sheet.iter_rows(values_only=True),
            start=1
        ):

            values = [
                str(value) if value is not None else ""
                for value in row
            ]

            if any(values):

                text += (
                    f"[Row {row_number}] "
                    + " | ".join(values)
                    + "\n"
                )

    workbook.close()

    return text


# -----------------------------------------
# DOCUMENT PREVIEW SECTIONS
# -----------------------------------------

def get_preview_sections(file):

    """
    Extract selectable text sections for preview.

    PDF       -> Pages
    PPTX      -> Slides
    DOCX      -> Paragraphs and tables
    TXT       -> Lines
    XLSX      -> Worksheets
    """

    extension = "." + file.name.rsplit(".", 1)[-1].lower()

    sections = []

    # PDF preview
    if extension == ".pdf":

        pdf = PdfReader(BytesIO(file.getvalue()))

        for page_number, page in enumerate(
            pdf.pages, start=1
        ):

            page_text = page.extract_text() or ""

            sections.append(
                (f"Page {page_number}", page_text)
            )

    # PowerPoint preview
    elif extension == ".pptx":

        presentation = Presentation(BytesIO(file.getvalue()))

        for slide_number, slide in enumerate(
            presentation.slides, start=1
        ):

            slide_title = ""

            if slide.shapes.title:
                slide_title = slide.shapes.title.text.strip()

            slide_text = []

            for shape in slide.shapes:

                if hasattr(shape, "text") and shape.text.strip():

                    if shape == slide.shapes.title:
                        continue

                    slide_text.append(shape.text.strip())

            heading = f"Slide {slide_number}"

            if slide_title:
                heading += f" - {slide_title}"

            sections.append(
                (heading, "\n\n".join(slide_text))
            )

    # Word preview
    elif extension == ".docx":

        document = Document(BytesIO(file.getvalue()))

        for paragraph_number, paragraph in enumerate(
            document.paragraphs, start=1
        ):

            if paragraph.text.strip():

                sections.append(
                    (
                        f"Paragraph {paragraph_number}",
                        paragraph.text
                    )
                )

        for table_number, table in enumerate(
            document.tables, start=1
        ):

            table_text = []

            for row_number, row in enumerate(
                table.rows, start=1
            ):

                table_text.append(
                    f"Row {row_number}: "
                    + " | ".join(
                        cell.text for cell in row.cells
                    )
                )

            sections.append(
                (
                    f"Table {table_number}",
                    "\n".join(table_text)
                )
            )

    # Text file preview
    elif extension == ".txt":

        content = file.getvalue().decode(
            "utf-8",
            errors="replace"
        )

        for line_number, line in enumerate(
            content.splitlines(), start=1
        ):

            sections.append(
                (f"Line {line_number}", line)
            )

    # Excel preview
    elif extension == ".xlsx":

        workbook = load_workbook(
            BytesIO(file.getvalue()),
            read_only=True,
            data_only=True
        )

        for sheet in workbook.worksheets:

            sheet_rows = []

            for row_number, row in enumerate(
                sheet.iter_rows(values_only=True),
                start=1
            ):

                values = [
                    str(value) if value is not None else ""
                    for value in row
                ]

                if any(values):

                    sheet_rows.append(
                        f"Row {row_number}: "
                        + " | ".join(values)
                    )

            sections.append(
                (
                    f"Worksheet: {sheet.title}",
                    "\n".join(sheet_rows)
                )
            )

        workbook.close()

    else:

        raise ValueError(
            f"Preview is not supported for {file.name}"
        )

    return [
        (title, content)
        for title, content in sections
        if content.strip()
    ]


# -----------------------------------------
# EXTRACT ALL ACTIVE DOCUMENTS
# -----------------------------------------

def extract_documents(files):

    supported_formats = {
        ".pdf": read_pdf,
        ".pptx": read_ppt,
        ".docx": read_docx,
        ".txt": read_txt,
        ".xlsx": read_excel
    }

    combined_text = ""
    errors = []

    for file in files:

        extension = "." + file.name.rsplit(".", 1)[-1].lower()

        reader = supported_formats.get(extension)

        if reader is None:

            errors.append(
                f"Unsupported file: {file.name}"
            )

            continue

        try:

            file_text = reader(file)

            if not file_text.strip():

                errors.append(
                    f"No readable text found in: {file.name}"
                )

                continue

            combined_text += (
                f"\n\n===== DOCUMENT: {file.name} =====\n"
                f"{file_text}"
            )

        except Exception as error:

            errors.append(
                f"{file.name}: {error}"
            )

    return combined_text, errors