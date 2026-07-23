import unittest
from unittest.mock import patch
import os
from pathlib import Path
import tempfile

from send_telegram import send_epub

class TestSendTelegram(unittest.TestCase):
    def setUp(self):
        # Create a temporary epub file
        self.temp_dir = tempfile.TemporaryDirectory()
        self.epub_path = Path(self.temp_dir.name) / "test.epub"
        self.epub_path.write_bytes(b"dummy epub content")

        # Save env var
        self.original_token = os.environ.get("TELEGRAM_BOT_TOKEN")

    def tearDown(self):
        self.temp_dir.cleanup()
        if self.original_token is not None:
            os.environ["TELEGRAM_BOT_TOKEN"] = self.original_token
        elif "TELEGRAM_BOT_TOKEN" in os.environ:
            del os.environ["TELEGRAM_BOT_TOKEN"]

    def test_missing_token(self):
        if "TELEGRAM_BOT_TOKEN" in os.environ:
            del os.environ["TELEGRAM_BOT_TOKEN"]

        result = send_epub(str(self.epub_path), "12345")
        self.assertFalse(result)

    def test_missing_file(self):
        os.environ["TELEGRAM_BOT_TOKEN"] = "fake_token"
        non_existent_path = Path(self.temp_dir.name) / "missing.epub"

        result = send_epub(str(non_existent_path), "12345")
        self.assertFalse(result)

    @patch("send_telegram._post_form")
    def test_successful_request(self, mock_post_form):
        os.environ["TELEGRAM_BOT_TOKEN"] = "fake_token"
        mock_post_form.return_value = {
            "ok": True,
            "result": {
                "document": {
                    "file_name": "test.epub",
                    "file_size": 1024
                }
            }
        }

        result = send_epub(str(self.epub_path), "12345")
        self.assertTrue(result)
        mock_post_form.assert_called_once()
        args, kwargs = mock_post_form.call_args
        self.assertEqual(args[0], "fake_token")
        self.assertEqual(args[1], "sendDocument")
        self.assertEqual(kwargs["fields"]["chat_id"], "12345")
        self.assertEqual(kwargs["fields"]["caption"], "")
        self.assertIn("document", kwargs["files"])
        self.assertEqual(kwargs["files"]["document"][0], "test.epub")
        self.assertEqual(kwargs["files"]["document"][1], b"dummy epub content")

    @patch("send_telegram._post_form")
    def test_failed_request(self, mock_post_form):
        os.environ["TELEGRAM_BOT_TOKEN"] = "fake_token"
        mock_post_form.return_value = {
            "ok": False,
            "description": "Bad Request: chat not found"
        }

        result = send_epub(str(self.epub_path), "12345")
        self.assertFalse(result)
        mock_post_form.assert_called_once()

if __name__ == "__main__":
    unittest.main()
