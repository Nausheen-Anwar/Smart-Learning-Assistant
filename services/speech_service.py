from io import BytesIO
from gtts import gTTS

def create_speech(
    answer: str,
    language: str = "English"
) -> bytes:

    if not answer or not answer.strip():
        raise ValueError(
            "There is no answer to convert into audio."
        )

    language_code = (
        "hi" if language == "Hindi" else "en"
    )

    audio_buffer = BytesIO()

    speech = gTTS(
        text=answer,
        lang=language_code
    )

    speech.write_to_fp(audio_buffer)

    audio_buffer.seek(0)

    return audio_buffer.read()