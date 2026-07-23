import unittest
from pipeline import strip_toc_lines

class TestStripTocLines(unittest.TestCase):
    def test_empty_string(self):
        self.assertEqual(strip_toc_lines(""), "")

    def test_no_toc_lines(self):
        text = "Hello world\nThis is a test"
        self.assertEqual(strip_toc_lines(text), text)

    def test_standard_toc_line(self):
        # Tests the happy path: 4+ dots followed by digits
        self.assertEqual(strip_toc_lines("Chapter 1 .... 12"), "")
        self.assertEqual(strip_toc_lines("1.1 Introduction ........ 5"), "")

    def test_toc_line_with_spaces_before_digits(self):
        # Tests variable spacing before the page number
        self.assertEqual(strip_toc_lines("Chapter 1 .....   42"), "")

    def test_toc_line_with_trailing_spaces(self):
        # Tests lines with trailing whitespace
        self.assertEqual(strip_toc_lines("Chapter 1 ...... 12   "), "")

    def test_mixed_text(self):
        # Tests text containing both TOC and non-TOC lines
        input_text = "Title\nChapter 1 ........ 5\nConclusion"
        expected = "Title\nConclusion"
        self.assertEqual(strip_toc_lines(input_text), expected)

if __name__ == '__main__':
    unittest.main()
