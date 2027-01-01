"""Gets the text out of a PDF (pypdf) or an image (Tesseract OCR)."""
import os
import shutil
from pathlib import Path

import pytesseract
from PIL import Image
from pypdf import PdfReader

WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if not shutil.which("tesseract") and os.path.exists(WINDOWS_TESSERACT):
    pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT


class UnreadableFile(Exception):
    pass


def get_text(path):
    path = Path(path)
    try:
        if path.stat().st_size == 0:
            raise UnreadableFile("file is empty")
        if path.suffix.lower() == ".pdf":
            text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
        elif path.suffix.lower() in (".png", ".jpg", ".jpeg"):
            with Image.open(path) as img:
                text = pytesseract.image_to_string(img, config="--psm 6")
        else:
            raise UnreadableFile(f"unsupported file type {path.suffix}")
    except UnreadableFile:
        raise
    except pytesseract.TesseractNotFoundError:
        raise UnreadableFile("Tesseract OCR is not installed (needed for images)")
    except Exception as e:  # damaged files raise many different errors
        raise UnreadableFile(f"cannot open file: {type(e).__name__}: {e}")
    if not text.strip():
        raise UnreadableFile("no text could be read")
    return text
