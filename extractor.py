import os
import json
import time
import pymupdf
from typing import Optional, Tuple
from dotenv import load_dotenv
from google import genai
from google.genai import types

from schemas import POData, validate_po_math

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def extract_text_from_pdf(file_path: str) -> str:
    """Extracts raw text from all pages of a PDF using PyMuPDF."""
    text_parts = []
    with pymupdf.open(file_path) as doc:
        for page in doc:
            text_parts.append(page.get_text("text"))
    return "\n".join(text_parts).strip()


def extract_po_with_gemini(
    file_path: str,
    vendor_hint: Optional[str] = None,
) -> Tuple[Optional[dict], Optional[str]]:
    """
    Extracts structured PO data using Gemini and validates the math.
    Returns (extracted_dict, error_message).
    """
    if not GEMINI_API_KEY or GEMINI_API_KEY == "PASTE_YOUR_GEMINI_API_KEY_HERE":
        return None, "GEMINI_API_KEY is missing in .env"

    raw_text = extract_text_from_pdf(file_path)
    if not raw_text:
        return None, "PDF contains no selectable text (may be a scanned image)."

    system_prompt = (
        "You are an expert Purchase Order data extraction engine for Tally accounting. "
        "Extract the PO details accurately into the requested JSON schema. "
        "Ensure all numeric values are clean floats without currency symbols or commas."
    )

    if vendor_hint:
        system_prompt += (
            f"\n\nIMPORTANT VENDOR MEMORY (apply these past human corrections):\n{vendor_hint}"
        )

    client = genai.Client(api_key=GEMINI_API_KEY)

    last_error = None
    for attempt in range(1, 4):  # Up to 3 attempts
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=f"{system_prompt}\n\n--- PURCHASE ORDER TEXT ---\n{raw_text}",
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=POData,
                    temperature=0.0,
                ),
            )
            parsed = POData.model_validate_json(response.text)
            math_error = validate_po_math(parsed)
            return parsed.model_dump(), math_error
        except Exception as exc:
            last_error = exc
            if ("503" in str(exc) or "429" in str(exc)) and attempt < 3:
                time.sleep(2 ** attempt)  # Wait 2s after attempt 1, 4s after attempt 2
                continue
            break

    return None, f"Gemini extraction failed: {last_error}"