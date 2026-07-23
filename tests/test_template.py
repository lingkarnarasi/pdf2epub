import unittest
from unittest.mock import patch
import logging

from modules.postprocessing.template import MarkdownFix

class TestMarkdownFix(unittest.TestCase):
    def test_apply_happy_path(self):
        fix = MarkdownFix(
            name="test_fix",
            pattern=r"foo",
            replacement="bar",
            description="Test fix"
        )
        content = "foo and foo"
        result = fix.apply(content)
        self.assertEqual(result, "bar and bar")

    def test_apply_regex_error(self):
        # Invalid regex pattern (unclosed character class)
        fix = MarkdownFix(
            name="test_fix",
            pattern=r"[unclosed",
            replacement="bar",
            description="Invalid regex"
        )
        content = "foo and foo"

        with self.assertLogs('modules.postprocessing.template', level='ERROR') as log:
            result = fix.apply(content)

        self.assertEqual(result, content)
        # Should catch `re.error` and log "Regex error in fix 'test_fix': ..."
        self.assertTrue(any("Regex error in fix 'test_fix'" in msg for msg in log.output))

    def test_apply_generic_exception(self):
        fix = MarkdownFix(
            name="test_fix",
            pattern=r"foo",
            replacement="bar",
            description="Test fix"
        )
        # Passing None to cause a TypeError inside re operations which will be caught as Exception
        with self.assertLogs('modules.postprocessing.template', level='ERROR') as log:
            result = fix.apply(None)

        self.assertIsNone(result)
        # Should catch Exception and log "Error applying fix 'test_fix': ..."
        self.assertTrue(any("Error applying fix 'test_fix'" in msg for msg in log.output))

if __name__ == '__main__':
    unittest.main()
