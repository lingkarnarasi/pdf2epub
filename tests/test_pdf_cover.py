import pytest
from unittest.mock import Mock, MagicMock
from pypdf import PdfReader
from pdf_cover import page_text_length

def test_page_text_length_happy_path():
    """Test page_text_length with a valid page that has text."""
    mock_reader = MagicMock(spec=PdfReader)
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "  HelloWorldTest  "
    mock_reader.pages = [mock_page]

    # Text length should be without whitespace: "HelloWorldTest" -> 14
    assert page_text_length(mock_reader, 0) == 14

def test_page_text_length_empty_text():
    """Test page_text_length with a page that has no text (returns empty string or None)."""
    mock_reader = MagicMock(spec=PdfReader)
    mock_page = MagicMock()

    # Test with empty string
    mock_page.extract_text.return_value = ""
    mock_reader.pages = [mock_page]
    assert page_text_length(mock_reader, 0) == 0

    # Test with None
    mock_page.extract_text.return_value = None
    mock_reader.pages = [mock_page]
    assert page_text_length(mock_reader, 0) == 0

def test_page_text_length_out_of_bounds():
    """Test page_text_length when index is out of bounds (raises IndexError)."""
    mock_reader = MagicMock(spec=PdfReader)
    # Give it an empty list so accessing index 0 will raise IndexError
    mock_reader.pages = []

    assert page_text_length(mock_reader, 0) == 0

def test_page_text_length_extract_text_exception():
    """Test page_text_length when extract_text raises an Exception."""
    mock_reader = MagicMock(spec=PdfReader)
    mock_page = MagicMock()
    mock_page.extract_text.side_effect = Exception("Parsing error")
    mock_reader.pages = [mock_page]

    assert page_text_length(mock_reader, 0) == 0
