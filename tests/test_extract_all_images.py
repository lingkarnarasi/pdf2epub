import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import pipeline

class TestExtractAllImages(unittest.TestCase):
    @patch('pypdf.PdfReader')
    def test_extract_all_images_error_path(self, mock_pdf_reader):
        mock_pdf_reader.side_effect = Exception("Invalid PDF")

        result = pipeline.extract_all_images('invalid_path.pdf', 'test_images')
        self.assertEqual(result, {})

if __name__ == '__main__':
    unittest.main()
