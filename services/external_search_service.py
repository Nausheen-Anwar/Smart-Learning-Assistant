
import os

import streamlit as st
from google import genai
from google.genai import types


def generate_external_answer(question, language="English"):

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        try:
            api_key = st.secrets["GEMINI_API_KEY"]
        except Exception:
            api_key = None

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is missing. Add a valid Gemini API key "
            "to your .env file or Streamlit Secrets."
        )

    # Remove accidental spaces, newlines and copied quotation marks.
    api_key = str(api_key).strip().strip('"').strip("'")

    # OAuth access tokens are not Gemini API keys.
    if api_key.lower().startswith("bearer ") or api_key.startswith("ya29."):
        raise ValueError(
            "The configured credential appears to be an OAuth access token. "
            "Use a Gemini API key created in Google AI Studio instead."
        )

    client = genai.Client(api_key=api_key)

    prompt = f"""
Answer the following question using information found through Google Search.

QUESTION:
{question}

LANGUAGE:
{language}

INSTRUCTIONS:
1. Explain in simple, beginner-friendly language.
2. Give detailed explanations and examples where useful.
3. Use current and relevant information.
4. Do not invent facts or sources.
5. Explain uncertainty or conflicting information.
6. Do not claim access to private or restricted social media content.
7. Answer in the requested language.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[
                types.Tool(
                    google_search=types.GoogleSearch()
                )
            ]
        ),
    )

    answer = response.text or "No answer was returned by external search."

    sources = []

    try:
        metadata = response.candidates[0].grounding_metadata

        if metadata and metadata.grounding_chunks:
            for chunk in metadata.grounding_chunks:

                web_item = getattr(chunk, "web", None)

                if web_item and getattr(web_item, "uri", None):
                    source = {
                        "title": (
                            getattr(web_item, "title", None)
                            or web_item.uri
                        ),
                        "url": web_item.uri,
                    }

                    if source not in sources:
                        sources.append(source)

    except (AttributeError, IndexError, TypeError):
        pass

    return answer, sources
