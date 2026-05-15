import logging

logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract all text from a PDF file using pdfplumber.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        Extracted text content from all pages.

    Raises:
        RuntimeError: If pdfplumber is not installed or extraction fails.
    """
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("pdfplumber is required. Install it with: pip install pdfplumber")

    logger.info("Extracting text from PDF: %s", pdf_path)
    try:
        with pdfplumber.open(pdf_path) as pdf:
            pages = []
            for page_num, page in enumerate(pdf.pages, start=1):
                text = page.extract_text()
                if text:
                    pages.append(text)
                logger.debug("Extracted page %d: %d characters", page_num, len(text or ""))
        full_text = "\n".join(pages)
        logger.info("Extracted %d characters from %d pages", len(full_text), len(pages))
        return full_text
    except Exception as e:
        raise RuntimeError(f"Failed to extract text from PDF '{pdf_path}': {e}")
