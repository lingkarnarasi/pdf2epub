import pytest
from pathlib import Path
from modules.pdf2md import get_default_output_dir

def test_get_default_output_dir_basic():
    """Test with a standard file name."""
    input_path = Path("document.pdf")
    expected = Path("document_md")
    assert get_default_output_dir(input_path) == expected

def test_get_default_output_dir_absolute():
    """Test with an absolute path."""
    input_path = Path("/usr/local/data/document.pdf")
    expected = Path("/usr/local/data/document_md")
    assert get_default_output_dir(input_path) == expected

def test_get_default_output_dir_relative():
    """Test with a relative path."""
    input_path = Path("subdir/document.pdf")
    expected = Path("subdir/document_md")
    assert get_default_output_dir(input_path) == expected

def test_get_default_output_dir_multiple_extensions():
    """Test with a file that has multiple dots in the name."""
    input_path = Path("data/document.v1.0.pdf")
    expected = Path("data/document.v1.0_md")
    assert get_default_output_dir(input_path) == expected

def test_get_default_output_dir_no_extension():
    """Test with a file that has no extension."""
    input_path = Path("document")
    expected = Path("document_md")
    assert get_default_output_dir(input_path) == expected
