
import os
import time
import tempfile
import subprocess

from pathlib import Path

import streamlit as st
from google import genai


# -----------------------------------------
# VIDEO LIMITS
# -----------------------------------------

MAX_VIDEO_SIZE = 100 * 1024 * 1024  # 100 MB
MAX_VIDEO_DURATION = 30 * 60  # 30 minutes

ALLOWED_EXTENSIONS = {
    ".mp4",
    ".mov",
}


# -----------------------------------------
# GEMINI API KEY
# -----------------------------------------

def get_api_key():

    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
    )

    try:
        api_key = (
            api_key
            or st.secrets.get("GEMINI_API_KEY")
            or st.secrets.get("GOOGLE_API_KEY")
        )
    except Exception:
        pass

    if not api_key:
        raise ValueError(
            "Gemini API key is missing. "
            "Add GEMINI_API_KEY to your .env file "
            "or Streamlit Cloud Secrets."
        )

    return api_key


# -----------------------------------------
# GEMINI MODEL
# -----------------------------------------

def get_model_name():

    model = os.getenv("GEMINI_VIDEO_MODEL")

    try:
        model = (
            model
            or st.secrets.get("GEMINI_VIDEO_MODEL")
        )
    except Exception:
        pass

    return model or "gemini-3.5-flash-lite"


# -----------------------------------------
# VALIDATE VIDEO
# -----------------------------------------

def validate_video(uploaded_video):

    file_name = uploaded_video.name
    extension = Path(file_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Only MP4 and MOV videos are supported."
        )

    video_bytes = uploaded_video.getvalue()

    if not video_bytes:
        raise ValueError(
            "The uploaded video is empty."
        )

    if len(video_bytes) > MAX_VIDEO_SIZE:
        raise ValueError(
            "Video size must not exceed 100 MB."
        )

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            suffix=extension,
            delete=False
        ) as temporary_file:

            temporary_file.write(video_bytes)
            temporary_path = temporary_file.name

        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                temporary_path,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )

        duration_text = result.stdout.strip()

        if not duration_text:
            raise ValueError(
                "Could not determine the video duration."
            )

        duration = float(duration_text)

        if duration <= 0:
            raise ValueError(
                "The video duration is invalid."
            )

        if duration > MAX_VIDEO_DURATION:
            raise ValueError(
                "Video duration must not exceed 30 minutes."
            )

        return duration

    except FileNotFoundError:

        raise RuntimeError(
            "FFprobe was not found. Install FFmpeg and make sure "
            "ffprobe is available in your system PATH."
        )

    except subprocess.TimeoutExpired:

        raise RuntimeError(
            "Video validation timed out."
        )

    except subprocess.CalledProcessError as error:

        details = (
            error.stderr.strip()
            if error.stderr
            else ""
        )

        raise ValueError(
            f"Could not read this video file. {details}"
        )

    finally:

        if (
            temporary_path
            and os.path.exists(temporary_path)
        ):
            os.remove(temporary_path)


# -----------------------------------------
# GENERATE VIDEO TRANSCRIPT USING GEMINI
# -----------------------------------------

def generate_video_transcript(uploaded_video):

    # Validate size, extension and duration.
    validate_video(uploaded_video)

    api_key = get_api_key()
    model_name = get_model_name()

    client = genai.Client(
        api_key=api_key
    )

    extension = Path(
        uploaded_video.name
    ).suffix.lower()

    temporary_path = None
    remote_file = None

    try:

        video_bytes = uploaded_video.getvalue()

        # Gemini Files API requires a local file path.
        with tempfile.NamedTemporaryFile(
            suffix=extension,
            delete=False
        ) as temporary_file:

            temporary_file.write(video_bytes)
            temporary_path = temporary_file.name

        # Upload video to Gemini.
        remote_file = client.files.upload(
            file=temporary_path
        )

        # Wait for Gemini to process the video.
        for attempt in range(60):

            remote_file = client.files.get(
                name=remote_file.name
            )

            file_state = getattr(
                remote_file,
                "state",
                None
            )

            state_name = getattr(
                file_state,
                "name",
                str(file_state)
            )

            if state_name == "ACTIVE":
                break

            if state_name == "FAILED":
                raise RuntimeError(
                    "Gemini could not process this video."
                )

            time.sleep(5)

        else:

            raise TimeoutError(
                "Gemini video processing took too long. "
                "Please try again."
            )

        # -----------------------------------------
        # ORIGINAL TIMESTAMPED TRANSCRIPTION PROMPT
        # -----------------------------------------

        prompt = """
You are a professional transcription assistant.

Create a faithful, timestamped transcript of the spoken audio
in this video.

Instructions:

1. Transcribe the spoken words as accurately as possible.
2. Preserve the original language of the speakers.
3. Do not translate the speech.
4. Do not summarize the video.
5. Do not invent words or information.
6. Include meaningful speaker changes when identifiable.
7. If a portion is unclear, mark it as [unclear].
8. Do not describe visual scenes unless they are necessary
   to understand spoken words.
9. Add a timestamp at the beginning of each spoken segment.
10. Use the format [HH:MM:SS], based on the video's timeline.
11. Place timestamps at the beginning of the relevant speech
    segment, not at arbitrary intervals.
12. Keep the transcript in chronological order.
13. Do not invent or guess timestamps when the timing cannot
    be determined reliably.
14. Return only the timestamped transcript.

Example format:

[00:00:05] Welcome to this lesson.

[00:00:14] Today we will learn about Python variables.

[00:00:32] A variable is used to store a value.

If the video contains no understandable speech, clearly state:

No understandable spoken audio was detected.
"""

        # -----------------------------------------
        # GENERATE TRANSCRIPT
        # -----------------------------------------

        response = client.models.generate_content(
            model=model_name,
            contents=[
                remote_file,
                prompt,
            ],
        )

        transcript = (
            response.text or ""
        ).strip()

        if not transcript:

            raise ValueError(
                "Gemini did not return a transcript."
            )

        if (
            "no understandable spoken audio was detected"
            in transcript.lower()
        ):

            raise ValueError(
                "No understandable spoken audio was detected "
                "in this video."
            )

        return transcript

    finally:

        # Delete the temporary local video.
        if (
            temporary_path
            and os.path.exists(temporary_path)
        ):

            os.remove(temporary_path)

        # Try to remove the temporary Gemini upload.
        if remote_file is not None:

            try:

                client.files.delete(
                    name=remote_file.name
                )

            except Exception:

                pass
