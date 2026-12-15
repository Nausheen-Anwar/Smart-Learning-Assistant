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

        text += f"\n[Page {page_number}]\n"
        text += page_text

    return text


# -----------------------------------------
# POWERPOINT READER
# -----------------------------------------

def read_ppt(file):

    presentation = Presentation(BytesIO(file.getvalue()))

    text = f"\n[Document: {file.name}]\n"

    for slide_number, slide in enumerate(
        presentation.slides,
        start=1
    ):

        text += f"\n[Slide {slide_number}]\n"

        for shape in slide.shapes:

            if hasattr(shape, "text") and shape.text.strip():

                text += shape.text + "\n"

    return text


# -----------------------------------------
# WORD READER
# -----------------------------------------

def read_docx(file):

    document = Document(BytesIO(file.getvalue()))

    text = f"\n[Document: {file.name}]\n"

    for paragraph in document.paragraphs:

        if paragraph.text.strip():

            text += paragraph.text + "\n"

    for table_number, table in enumerate(
        document.tables,
        start=1
    ):

        text += f"\n[Table {table_number}]\n"

        for row in table.rows:

            row_values = [
                cell.text.strip()
                for cell in row.cells
            ]

            text += " | ".join(row_values) + "\n"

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
        content.splitlines(),
        start=1
    ):

        text += f"\n[Line {line_number}] {line}"

    return text


# -----------------------------------------
# EXCEL READER
# -----------------------------------------

def read_excel(file):

    workbook = load_workbook(
        BytesIO(file.getvalue()),
        data_only=True
    )

    text = f"\n[Document: {file.name}]\n"

    try:

        for worksheet in workbook.worksheets:

            text += f"\n[Worksheet: {worksheet.title}]\n"

            for row in worksheet.iter_rows(values_only=True):

                row_values = [
                    str(value)
                    for value in row
                    if value is not None
                ]

                if row_values:

                    text += " | ".join(row_values) + "\n"

    finally:

        workbook.close()

    return text


# -----------------------------------------
# VIDEO TRANSCRIPT READER
# -----------------------------------------

def read_video(file):

    transcript = getattr(file, "transcript", None)

    if not transcript or not transcript.strip():

        raise ValueError(
            f"No transcript is available for video: {file.name}"
        )

    return (
        f"\n[Video: {file.name}]\n"
        "[Video Transcript]\n"
        f"{transcript}\n"
    )


# -----------------------------------------
# DOCUMENT PREVIEW SECTIONS
# -----------------------------------------

def get_preview_sections(file):

    extension = file.name.lower().split(".")[-1]

    sections = []

    # PDF
    if extension == "pdf":

        pdf = PdfReader(BytesIO(file.getvalue()))

        for page_number, page in enumerate(
            pdf.pages,
            start=1
        ):

            page_text = page.extract_text() or ""

            if page_text.strip():

                sections.append(
                    (
                        f"Page {page_number}",
                        page_text
                    )
                )

    # POWERPOINT
    elif extension == "pptx":

        presentation = Presentation(
            BytesIO(file.getvalue())
        )

        for slide_number, slide in enumerate(
            presentation.slides,
            start=1
        ):

            slide_text = []

            for shape in slide.shapes:

                if hasattr(shape, "text") and shape.text.strip():

                    slide_text.append(shape.text)

            content = "\n".join(slide_text)

            if content.strip():

                sections.append(
                    (
                        f"Slide {slide_number}",
                        content
                    )
                )

    # WORD
    elif extension == "docx":

        document = Document(BytesIO(file.getvalue()))

        for paragraph_number, paragraph in enumerate(
            document.paragraphs,
            start=1
        ):

            if paragraph.text.strip():

                sections.append(
                    (
                        f"Paragraph {paragraph_number}",
                        paragraph.text
                    )
                )

        for table_number, table in enumerate(
            document.tables,
            start=1
        ):

            table_text = []

            for row in table.rows:

                row_values = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                table_text.append(
                    " | ".join(row_values)
                )

            content = "\n".join(table_text)

            if content.strip():

                sections.append(
                    (
                        f"Table {table_number}",
                        content
                    )
                )

    # TEXT
    elif extension == "txt":

        content = file.getvalue().decode(
            "utf-8",
            errors="replace"
        )

        for line_number, line in enumerate(
            content.splitlines(),
            start=1
        ):

            if line.strip():

                sections.append(
                    (
                        f"Line {line_number}",
                        line
                    )
                )

    # EXCEL
    elif extension == "xlsx":

        workbook = load_workbook(
            BytesIO(file.getvalue()),
            data_only=True
        )

        try:

            for worksheet in workbook.worksheets:

                rows = []

                for row in worksheet.iter_rows(
                    values_only=True
                ):

                    row_values = [
                        str(value)
                        for value in row
                        if value is not None
                    ]

                    if row_values:

                        rows.append(
                            " | ".join(row_values)
                        )

                content = "\n".join(rows)

                if content.strip():

                    sections.append(
                        (
                            f"Worksheet: {worksheet.title}",
                            content
                        )
                    )

        finally:

            workbook.close()

    # VIDEO
    elif extension in ("mp4", "mov"):

        transcript = getattr(file, "transcript", None)

        if transcript and transcript.strip():

            sections.append(
                (
                    "Video Transcript",
                    transcript
                )
            )

    else:

        raise ValueError(
            f"Unsupported file format: .{extension}"
        )

    return [
        (title, content)
        for title, content in sections
        if content and content.strip()
    ]


# -----------------------------------------
# EXTRACT SELECTED DOCUMENTS
# -----------------------------------------

def extract_documents(files):

    supported_formats = {
        ".pdf": read_pdf,
        ".pptx": read_ppt,
        ".docx": read_docx,
        ".txt": read_txt,
        ".xlsx": read_excel,
        ".mp4": read_video,
        ".mov": read_video,
    }

    combined_text = ""
    errors = []

    for file in files:

        extension = "." + file.name.lower().split(".")[-1]

        reader = supported_formats.get(extension)

        if reader is None:

            errors.append(
                f"Unsupported document format: {file.name}"
            )

            continue

        try:

            combined_text += reader(file)

        except Exception as error:

            errors.append(
                f"Could not read {file.name}: {error}"
            )

    return combined_text, errors
