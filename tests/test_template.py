import unittest
from modules.postprocessing.template import MarkdownFix

class TestMarkdownFixApply(unittest.TestCase):
    def test_apply_happy_path(self):
        """Test a successful regex replacement."""
        fix = MarkdownFix("test_fix", r"foo", "bar", "Test fix")
        content = "this is foo"
        expected = "this is bar"
        self.assertEqual(fix.apply(content), expected)

    def test_apply_no_match(self):
        """Test when the pattern does not match anything in the content."""
        fix = MarkdownFix("test_fix", r"foo", "bar", "Test fix")
        content = "this is baz"
        expected = "this is baz"
        self.assertEqual(fix.apply(content), expected)

    def test_apply_multiline(self):
        """Test that re.MULTILINE flag works correctly."""
        # ^ should match start of each line
        fix = MarkdownFix("test_fix", r"^foo", "bar", "Test fix")
        content = "foo\nfoo\nfoo"
        expected = "bar\nbar\nbar"
        self.assertEqual(fix.apply(content), expected)

    def test_apply_invalid_regex(self):
        """Test that an invalid regex pattern returns the original content."""
        fix = MarkdownFix("test_fix", r"(unclosed", "bar", "Test fix")
        content = "some content"
        self.assertEqual(fix.apply(content), content)

    def test_apply_exception_handling(self):
        """Test generic exception handling returning original content."""
        fix = MarkdownFix("test_fix", r"foo", "bar", "Test fix")
        # Passing a non-string type like an integer will raise a TypeError
        # which is caught by the generic Exception block
        content = 123
        self.assertEqual(fix.apply(content), content)

if __name__ == '__main__':
    unittest.main()
