import unittest
import sys
import os

# Add the parent directory to sys.path so we can import from pipeline
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from pipeline import normalize_text

class TestNormalizeText(unittest.TestCase):

    def test_basic_whitespace_removal(self):
        """Test that multiple spaces are reduced to a single space."""
        self.assertEqual(normalize_text("hello   world"), "hello world")
        self.assertEqual(normalize_text("  hello  world  "), "hello world")

    def test_newlines_and_tabs(self):
        """Test that newlines, tabs, and carriage returns are handled correctly."""
        self.assertEqual(normalize_text("hello\nworld"), "hello world")
        self.assertEqual(normalize_text("hello\tworld"), "hello world")
        self.assertEqual(normalize_text("hello\r\nworld"), "hello world")
        self.assertEqual(normalize_text("hello \n \t world"), "hello world")

    def test_mixed_case(self):
        """Test that text is converted to lowercase."""
        self.assertEqual(normalize_text("Hello World"), "hello world")
        self.assertEqual(normalize_text("HELLO WORLD"), "hello world")
        self.assertEqual(normalize_text("hElLo wOrLd"), "hello world")

    def test_punctuation_removal(self):
        """Test that non-alphanumeric characters (except spaces) are removed."""
        self.assertEqual(normalize_text("hello, world!"), "hello world")
        self.assertEqual(normalize_text("it's a test."), "its a test")
        self.assertEqual(normalize_text("what-about-hyphens?"), "whatabouthyphens")
        self.assertEqual(normalize_text("numbers: 123 456."), "numbers 123 456")

    def test_edge_cases(self):
        """Test edge cases like empty strings and whitespace-only strings."""
        self.assertEqual(normalize_text(""), "")
        self.assertEqual(normalize_text("    "), "")
        self.assertEqual(normalize_text("\n\t\n"), "")

    def test_mixed_scenarios(self):
        """Test a combination of whitespace, case, and punctuation."""
        self.assertEqual(
            normalize_text("  Hello,\n\nWorld!  \tThis is a test.  123 "),
            "hello world this is a test 123"
        )

if __name__ == '__main__':
    unittest.main()
