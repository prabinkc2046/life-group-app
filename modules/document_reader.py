"""Prepare ordered study pages in memory. Only extract_text sends images to DeepSeek."""
from contextlib import closing
from io import BytesIO
from math import isfinite
from threading import Lock

import pypdfium2 as pdfium
from PIL import Image, ImageOps

from modules.ai_client import call_ai

MAX_PAGES = 10
MAX_BYTES = 20 * 1024 * 1024
MAX_EDGE = 2200
_PDF_LOCK = Lock()  # PDFium calls must be serialised across Streamlit sessions.


class DocumentError(ValueError):
    """An upload problem that can be shown in the editor."""


def _encode(image):
    image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
    if "A" in image.getbands() or "transparency" in image.info:
        rgba = image.convert("RGBA")
        rgb = Image.new("RGB", rgba.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
    else:
        rgb = image.convert("RGB")
    output = BytesIO()
    rgb.save(output, format="JPEG", quality=92, subsampling=0)
    return output.getvalue()


def _photo(data):
    with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as image:
        if image.width * image.height > 50_000_000:
            raise DocumentError("Resize photos larger than 50 megapixels before uploading.")
        image.draft("RGB", (MAX_EDGE, MAX_EDGE))
        return _encode(ImageOps.exif_transpose(image))


def _pdf(data, pages):
    with _PDF_LOCK, closing(pdfium.PdfDocument(data)) as document:
        count = len(document)
        if not count:
            raise DocumentError("This PDF contains no pages.")
        if len(pages) + count > MAX_PAGES:
            raise DocumentError(f"Choose at most {MAX_PAGES} pages in total.")
        for index in range(count):
            with closing(document[index]) as page:
                size = page.get_size()
                if not all(isfinite(n) and n > 0 for n in size):
                    raise DocumentError(f"Invalid page size on PDF page {index + 1}.")
                with closing(page.render(scale=MAX_EDGE / max(size))) as bitmap:
                    with bitmap.to_pil() as image:
                        pages.append(_encode(image))


def prepare_images(files) -> list[bytes]:
    """Accept one Streamlit upload, raw bytes, or an ordered list of either."""
    if isinstance(files, bytes) or hasattr(files, "getvalue"):
        files = [files]
    pages = []
    total = 0
    for index, upload in enumerate(files or [], 1):
        if len(pages) >= MAX_PAGES:
            raise DocumentError(f"Choose at most {MAX_PAGES} pages in total.")
        data = upload if isinstance(upload, bytes) else upload.getvalue()
        total += len(data)
        if total > MAX_BYTES:
            raise DocumentError("Choose files totalling 20 MB or less.")
        if not data:
            raise DocumentError(f"File {index} is empty.")
        pdf = data.lstrip().startswith(b"%PDF-")
        try:
            if pdf:
                _pdf(data, pages)
            else:
                pages.append(_photo(data))
        except DocumentError:
            raise
        except (pdfium.PdfiumError, OSError, ValueError, RuntimeError,
                OverflowError, Image.DecompressionBombError) as exc:
            hint = "Choose an unlocked PDF." if pdf else "Choose a valid PNG or JPEG."
            raise DocumentError(f"Could not read file {index}. {hint}") from exc
    if not pages:
        raise DocumentError("Choose a PDF, PNG or JPEG first.")
    return pages


def extract_text(files, *, progress=None) -> str:
    """Transcribe each page with a single-image request. Return only a complete result."""
    pages = prepare_images(files)
    parts = []
    for number, image in enumerate(pages, 1):
        if progress is not None:
            progress(number, len(pages))
        text = call_ai(
            "Transcribe the study material in reading order. Preserve the language, "
            "topic, Bible references, headings, numbering, questions, supplied answers "
            "and reflections. Never answer a question or invent missing text. "
            "Mark unreadable words [unclear]. Omit unrelated app controls, adverts "
            "and background windows. Return plain text only.",
            f"Transcribe page {number} of {len(pages)}.",
            images=image, max_tokens=8192, timeout=120,
        )
        parts.append(text)
    return "\n\n".join(parts)