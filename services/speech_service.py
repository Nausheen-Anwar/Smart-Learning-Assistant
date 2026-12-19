import re
from io import BytesIO
from gtts import gTTS


def clean_text_for_speech(text: str) -> str:
    
    if not text:
        return ""

    cleaned_lines = []

    for raw_line in (
        text.replace("\r\n", "\n")
        .replace("\r", "\n")
        .split("\n")
    ):

        line = raw_line.strip()

        if not line:
            cleaned_lines.append("")
            continue

        # Remove Markdown horizontal separators.
        # Examples: ---, ----, ***, ___
        if re.fullmatch(r"[-*_]{3,}", line):
            continue

        # Remove Markdown heading markers.
        line = re.sub(
            r"^\s{0,3}#{1,6}\s*",
            "",
            line
        )

        # Remove Markdown bullet markers.
        line = re.sub(
            r"^\s*[-*+]\s+",
            "",
            line
        )

        # Remove Markdown emphasis markers.
        line = re.sub(
            r"(?<!\w)(\*\*|__)(.*?)\1(?!\w)",
            r"\2",
            line
        )

        line = re.sub(
            r"(?<!\w)(\*|_)(.*?)\1(?!\w)",
            r"\2",
            line
        )

        # Remove inline code markers.
        line = line.replace("`", "")

        # Remove repeated standalone dash punctuation.
        # Does not remove normal hyphens or minus operators
        # inside formulas, such as A-B or A - B.
        line = re.sub(
            r"(?<!\w)[–—―]{1,}(?!\w)",
            " ",
            line
        )

        # Remove repeated standalone ASCII dashes.
        # A single minus sign is preserved.
        line = re.sub(
            r"(?<![\w])-{2,}(?![\w])",
            " ",
            line
        )

        # Clean repeated Markdown punctuation in headings.
        is_heading = (
            len(line) <= 100
            and (
                raw_line.lstrip().startswith("#")
                or line.endswith(":")
                or (
                    line.isupper()
                    and len(line.split()) <= 12
                )
            )
        )

        if is_heading:

            # Protect formula-like text before cleaning
            # heading punctuation.
            formulas = []

            def protect_formula(match):
                formulas.append(match.group(0))
                return f"FORMULAPROTECT{len(formulas) - 1}END"

            line = re.sub(
                r"(?<!\w)[A-Za-z_][A-Za-z0-9_.]*\s*="
                r"\s*[^,;]+",
                protect_formula,
                line
            )

            line = re.sub(
                r"[;#*]+",
                " ",
                line
            )

            line = re.sub(
                r"[!?]{2,}",
                " ",
                line
            )

            line = re.sub(
                r"\s+",
                " ",
                line
            ).strip()

            for index, formula in enumerate(formulas):
                line = line.replace(
                    f"FORMULAPROTECT{index}END",
                    formula
                )

        # Remove leftover repeated Markdown heading markers.
        line = re.sub(
            r"#{2,}",
            " ",
            line
        )

        # Normalize excessive spaces.
        line = re.sub(
            r"[ \t]{2,}",
            " ",
            line
        ).strip()

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def create_speech(
    answer: str,
    language: str = "English"
) -> bytes:

    cleaned_answer = clean_text_for_speech(answer)

    if not cleaned_answer:
        raise ValueError(
            "There is no readable answer to convert into audio."
        )

    language_code = (
        "hi" if language == "Hindi" else "en"
    )

    audio_buffer = BytesIO()

    speech = gTTS(
        text=cleaned_answer,
        lang=language_code
    )

    speech.write_to_fp(audio_buffer)

    audio_buffer.seek(0)

    return audio_buffer.read()
