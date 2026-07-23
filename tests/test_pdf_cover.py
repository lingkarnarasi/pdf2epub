import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path
from PIL import Image

import pdf_cover
from pdf_cover import extract_cover_from_pdf

@patch("pdf_cover.PdfReader")
@patch("pdf_cover.detect_cover_page")
def test_extract_cover_from_pdf_no_cover_detected(mock_detect, mock_reader):
    """Test that it returns None when no cover page is detected."""
    mock_detect.return_value = None

    result = extract_cover_from_pdf("dummy.pdf", Path("images_dir"))

    assert result is None
    mock_reader.assert_called_once_with("dummy.pdf")
    mock_detect.assert_called_once()


@patch("pdf_cover.PdfReader")
@patch("pdf_cover.detect_cover_page")
@patch("pdf_cover.page_text_length")
@patch("pdf_cover.page_has_images")
@patch("pdf_cover.extract_cover_image")
def test_extract_cover_from_pdf_image_extraction_success(
    mock_extract, mock_has_images, mock_text_len, mock_detect, mock_reader
):
    """Test that it returns the filename directly when extract_cover_image succeeds."""
    mock_detect.return_value = 0
    mock_extract.return_value = "extracted_cover.jpg"

    result = extract_cover_from_pdf("dummy.pdf", Path("images_dir"))

    assert result == "extracted_cover.jpg"
    mock_extract.assert_called_once()
    mock_detect.assert_called_once()


@patch("pdf_cover.PdfReader")
@patch("pdf_cover.detect_cover_page")
@patch("pdf_cover.page_text_length")
@patch("pdf_cover.page_has_images")
@patch("pdf_cover.extract_cover_image")
@patch("pdf_cover.pdfium", create=True)  # Using create=True for optional import
def test_extract_cover_from_pdf_fallback_success(
    mock_pdfium, mock_extract, mock_has_images, mock_text_len, mock_detect, mock_reader
):
    """Test the fallback rendering process when extract_cover_image fails."""
    mock_detect.return_value = 0
    mock_extract.return_value = None

    # Mocking pypdfium2 behavior
    mock_pdf = MagicMock()
    mock_pdfium.PdfDocument.return_value = mock_pdf
    mock_page = MagicMock()
    mock_pdf.__getitem__.return_value = mock_page
    mock_bitmap = MagicMock()
    mock_page.render.return_value = mock_bitmap

    # Mocking PIL Image behavior
    mock_pil = MagicMock(spec=Image.Image)
    mock_pil.mode = 'RGB'
    mock_pil.size = (800, 600)  # Dimensions to not require resize or require ratio=1.0
    mock_bitmap.to_pil.return_value = mock_pil

    images_dir = Path("images_dir")

    with patch.dict("sys.modules", {"pypdfium2": mock_pdfium}):
        result = extract_cover_from_pdf("dummy.pdf", images_dir)

    assert result == "cover.jpg"
    mock_pdfium.PdfDocument.assert_called_once_with("dummy.pdf")
    mock_page.render.assert_called_once_with(scale=2.5)
    mock_pil.save.assert_called_once_with(images_dir / "cover.jpg", 'JPEG', quality=88, optimize=True)


@patch("pdf_cover.PdfReader")
@patch("pdf_cover.detect_cover_page")
@patch("pdf_cover.page_text_length")
@patch("pdf_cover.page_has_images")
@patch("pdf_cover.extract_cover_image")
@patch("pdf_cover.pdfium", create=True)
def test_extract_cover_from_pdf_fallback_failure(
    mock_pdfium, mock_extract, mock_has_images, mock_text_len, mock_detect, mock_reader
):
    """Test that it returns None when fallback rendering fails."""
    mock_detect.return_value = 0
    mock_extract.return_value = None

    # Simulate pypdfium2 error
    mock_pdfium.PdfDocument.side_effect = Exception("Failed to load PDF")

    images_dir = Path("images_dir")

    with patch.dict("sys.modules", {"pypdfium2": mock_pdfium}):
        result = extract_cover_from_pdf("dummy.pdf", images_dir)

    assert result is None
