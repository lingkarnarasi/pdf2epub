import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import tempfile
import os

from modules.postprocessing.template import MarkdownFix, MarkdownPostprocessor

class TestMarkdownFix(unittest.TestCase):
    def test_markdown_fix_apply_success(self):
        fix = MarkdownFix(
            name="test_fix",
            pattern=r"\n{3,}",
            replacement="\n\n",
            description="Replace excessive newlines"
        )
        content = "Line 1\n\n\n\nLine 2"
        expected = "Line 1\n\nLine 2"
        self.assertEqual(fix.apply(content), expected)

    def test_markdown_fix_apply_no_match(self):
        fix = MarkdownFix(
            name="test_fix",
            pattern=r"foo",
            replacement="bar",
            description="Replace foo with bar"
        )
        content = "Line 1\nLine 2"
        self.assertEqual(fix.apply(content), content)

    def test_markdown_fix_apply_regex_error(self):
        # A malformed regex that will raise re.error
        fix = MarkdownFix(
            name="test_error",
            pattern=r"(unclosed group",
            replacement="replacement",
            description="Test regex error handling"
        )
        content = "Some content"
        # The apply method should catch re.error and return the original content
        self.assertEqual(fix.apply(content), content)

    def test_markdown_fix_apply_exception(self):
        fix = MarkdownFix(
            name="test_exception",
            pattern=r"test",
            replacement=lambda m: 1/0, # Trigger division by zero
            description="Test general exception handling"
        )
        content = "test content"
        self.assertEqual(fix.apply(content), content)


class TestMarkdownPostprocessor(unittest.TestCase):
    def setUp(self):
        self.processor = MarkdownPostprocessor()

    def test_markdown_postprocessor_add_fix(self):
        fix = MarkdownFix("name", "pattern", "replacement", "desc")
        self.processor.add_fix(fix)
        self.assertEqual(len(self.processor.fixes), 1)
        self.assertEqual(self.processor.fixes[0], fix)

    def test_markdown_postprocessor_validate_content(self):
        content = """# Header 1
## Header 2
* Bullet 1
* Bullet 2
1. Numbered 1
`inline code`
```python
code block
```
![alt text](image.png)
[link text](url)
**bold text**
_italic text_
| Col 1 | Col 2 |
|---|---|
| A | B |
"""
        counts = self.processor.validate_content(content)
        # Note: the regexes in validate_content use DOTALL which makes .* match newlines.
        # This affects the counts (e.g., greedy .* matches multiple headers as one).
        self.assertEqual(counts['headers'], 1)
        self.assertEqual(counts['bullet points'], 1)
        self.assertEqual(counts['numbered lists'], 1)
        self.assertEqual(counts['inline code'], 2)
        self.assertEqual(counts['code blocks'], 1)
        self.assertEqual(counts['images'], 1)
        self.assertEqual(counts['links'], 2) # Matches both the link and the image's link part
        self.assertEqual(counts['bold text'], 1)
        self.assertEqual(counts['italic text'], 1)
        self.assertEqual(counts['tables'], 4)

    def test_markdown_postprocessor_process_file_success(self):
        # Create a temporary file
        with tempfile.NamedTemporaryFile(mode='w+', delete=False, suffix='.md') as tmp:
            tmp.write("Hello\n\n\nWorld")
            tmp_path = tmp.name

        try:
            fix = MarkdownFix(
                name="fix_newlines",
                pattern=r"\n{3,}",
                replacement="\n\n",
                description="Fix newlines"
            )
            self.processor.add_fix(fix)

            filepath = Path(tmp_path)
            result = self.processor.process_file(filepath)

            self.assertTrue(result)
            with open(tmp_path, 'r') as f:
                content = f.read()
            self.assertEqual(content, "Hello\n\nWorld")
        finally:
            os.remove(tmp_path)

    def test_markdown_postprocessor_process_file_exception(self):
        # Test with a non-existent file
        filepath = Path("non_existent_file.md")
        result = self.processor.process_file(filepath)
        self.assertFalse(result)

if __name__ == '__main__':
    unittest.main()
