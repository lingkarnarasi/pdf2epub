import unittest
from pipeline import strip_toc_lines

class TestStripTocLines(unittest.TestCase):
    def test_normal_text(self):
        text = "This is a normal sentence without any dot leaders."
        self.assertEqual(strip_toc_lines(text), text)

    def test_toc_with_page_number(self):
        text = "Chapter 1 .... 42"
        self.assertEqual(strip_toc_lines(text), "")

        text2 = "Introduction ....................... 1"
        self.assertEqual(strip_toc_lines(text2), "")

        text3 = "Conclusion... 100 "
        self.assertEqual(strip_toc_lines(text3), "")

    def test_toc_without_page_number(self):
        text = "Chapter 2 ...."
        self.assertEqual(strip_toc_lines(text), "")

        text2 = "Part 1 ...................."
        self.assertEqual(strip_toc_lines(text2), "")

    def test_long_line_with_dots(self):
        # Line length must be >= 90 characters
        base_text = "This is a very long line that happens to have some dots in it, like an ellipsis... "
        padding = "a" * (90 - len(base_text))
        text = base_text + padding
        self.assertEqual(strip_toc_lines(text), text)

    def test_multiline_mixed(self):
        text = (
            "Title Page\n"
            "Chapter 1 .... 42\n"
            "Some normal text here.\n"
            "Chapter 2 ....\n"
            "More normal text."
        )
        expected = (
            "Title Page\n"
            "Some normal text here.\n"
            "More normal text."
        )
        self.assertEqual(strip_toc_lines(text), expected)

if __name__ == '__main__':
    unittest.main()
