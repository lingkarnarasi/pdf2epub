import unittest
from unittest.mock import MagicMock
from pdf_cover import page_text_length

class TestPageTextLength(unittest.TestCase):
    def test_standard_text(self):
        reader = MagicMock()
        page = MagicMock()
        page.extract_text.return_value = "HelloWorld"
        reader.pages = [page]
        self.assertEqual(page_text_length(reader, 0), 10)

    def test_whitespace_text(self):
        reader = MagicMock()
        page = MagicMock()
        page.extract_text.return_value = "  ABC  "
        reader.pages = [page]
        self.assertEqual(page_text_length(reader, 0), 3)

    def test_empty_string(self):
        reader = MagicMock()
        page = MagicMock()
        page.extract_text.return_value = ""
        reader.pages = [page]
        self.assertEqual(page_text_length(reader, 0), 0)

    def test_none_text(self):
        reader = MagicMock()
        page = MagicMock()
        page.extract_text.return_value = None
        reader.pages = [page]
        self.assertEqual(page_text_length(reader, 0), 0)

    def test_exception_on_extract(self):
        reader = MagicMock()
        page = MagicMock()
        page.extract_text.side_effect = Exception("Mocked Exception")
        reader.pages = [page]
        self.assertEqual(page_text_length(reader, 0), 0)

    def test_out_of_bounds_index(self):
        reader = MagicMock()
        reader.pages = []  # Empty list to trigger IndexError
        self.assertEqual(page_text_length(reader, 0), 0)
        self.assertEqual(page_text_length(reader, 99), 0)

if __name__ == '__main__':
    unittest.main()
