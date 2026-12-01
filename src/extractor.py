import io
from typing import Tuple
import fitz  # PyMuPDF
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

_ocr_engine = None


def get_ocr_engine() -> RapidOCR:
    """Lazy-load RapidOCR once so models stay cached in memory."""
    global _ocr_engine
    if _ocr_engine is None:
        _ocr_engine = RapidOCR()
    return _ocr_engine


def _run_ocr_on_pil(image: Image.Image) -> str:
    """Preprocess a PIL image and run local RapidOCR."""
    rgb_image = image.convert("RGB")

    # Upscale small images for cleaner text recognition
    width, height = rgb_image.size
    if width < 1000:
        scale = 1000 / width
        rgb_image = rgb_image.resize(
            (int(width * scale), int(height * scale)),
            Image.Resampling.LANCZOS,
        )

    img_array = np.array(rgb_image)
    ocr = get_ocr_engine()
    result, _ = ocr(img_array)

    if not result:
        return ""

    lines = [line[1] for line in result if len(line) >= 2 and line[1].strip()]
    return "\n".join(lines)


def extract_text_from_file(file_bytes: bytes, filename: str) -> Tuple[str, str]:
    """
    Extract text from PDF, JPG, JPEG, or PNG.
    Returns: (extracted_text, extraction_method)
    """
    ext = filename.lower().rsplit(".", 1)[-1]

    if ext == "pdf":
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        digital_pages = [page.get_text("text") for page in doc]
        digital_text = "\n".join(digital_pages).strip()

        # If digital text is sufficient, return immediately
        if len(digital_text) >= 60:
            doc.close()
            return digital_text, "PDF (Digital Text)"

        # Fallback for scanned / image-based PDFs using PyMuPDF rendering + RapidOCR
        ocr_pages = []
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            page_text = _run_ocr_on_pil(img)
            if page_text:
                ocr_pages.append(page_text)
        doc.close()
        return "\n".join(ocr_pages).strip(), "PDF (Local RapidOCR Fallback)"

    elif ext in {"jpg", "jpeg", "png"}:
        img = Image.open(io.BytesIO(file_bytes))
        text = _run_ocr_on_pil(img)
        return text.strip(), f"Image ({ext.upper()} - Local RapidOCR)"

    else:
        raise ValueError(f"Unsupported file format: .{ext}")