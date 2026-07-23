import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import sys

class TestMain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Patch sys.modules safely using patch.dict to clean up after tests
        cls.sys_modules_patcher = patch.dict('sys.modules', {
            'marker': MagicMock(),
            'regex': MagicMock(),
            'pypub': MagicMock(),
            'PIL': MagicMock(),
            'torch': MagicMock()
        })
        cls.sys_modules_patcher.start()

        # Import main now that modules are mocked
        import main
        cls.main_module = main

    @classmethod
    def tearDownClass(cls):
        cls.sys_modules_patcher.stop()

    def setUp(self):
        # Patch the functions correctly based on how they are imported in main.py
        # main.py does: import modules.pdf2md as pdf2md
        self.patchers = [
            patch('main.torch'),
            patch('main.argparse.ArgumentParser.parse_args'),
            patch('main.pdf2md.get_default_input_dir'),
            patch('main.pdf2md.add_pdfs_to_queue'),
            patch('main.pdf2md.get_default_output_dir'),
            patch('main.pdf2md.convert_pdf'),
            patch('main.mark2epub.convert_to_epub'),
            patch('sys.stdout', new_callable=MagicMock)
        ]

        self.mock_torch = self.patchers[0].start()
        self.mock_parse_args = self.patchers[1].start()
        self.mock_get_in_dir = self.patchers[2].start()
        self.mock_add_queue = self.patchers[3].start()
        self.mock_get_out_dir = self.patchers[4].start()
        self.mock_convert_pdf = self.patchers[5].start()
        self.mock_convert_epub = self.patchers[6].start()
        self.mock_stdout = self.patchers[7].start()

    def tearDown(self):
        for p in reversed(self.patchers):
            p.stop()

    def test_main_default_args(self):
        self.mock_parse_args.return_value = MagicMock(
            input_path=None, output_path=None, max_pages=None,
            start_page=None, skip_epub=False, skip_md=False
        )
        self.mock_get_in_dir.return_value = Path("default_in")

        pdf_mock = MagicMock()
        pdf_mock.name = "test.pdf"
        pdf_mock.stem = "test"
        self.mock_add_queue.return_value = [pdf_mock]

        mock_out_dir = MagicMock()
        mock_out_dir.parent = Path("default_out")
        self.mock_get_out_dir.return_value = mock_out_dir

        self.main_module.main()

        self.mock_get_in_dir.assert_called_once()
        self.mock_add_queue.assert_called_once_with(Path("default_in"))
        self.mock_get_out_dir.assert_called_once_with(pdf_mock)
        self.mock_convert_pdf.assert_called_once_with(
            str(pdf_mock), mock_out_dir, None, None
        )
        self.mock_convert_epub.assert_called_once_with(mock_out_dir, mock_out_dir.parent)

    def test_main_custom_paths(self):
        self.mock_parse_args.return_value = MagicMock(
            input_path="custom_in", output_path="custom_out",
            max_pages=10, start_page=5, skip_epub=False, skip_md=False
        )

        pdf_mock = MagicMock()
        pdf_mock.name = "test2.pdf"
        pdf_mock.stem = "test2"
        self.mock_add_queue.return_value = [pdf_mock]

        self.main_module.main()

        self.mock_add_queue.assert_called_once_with(Path("custom_in"))
        expected_md_dir = Path("custom_out") / "test2"
        self.mock_convert_pdf.assert_called_once_with(
            str(pdf_mock), expected_md_dir, 10, 5
        )
        self.mock_convert_epub.assert_called_once_with(expected_md_dir, Path("custom_out"))

    def test_main_skip_flags(self):
        self.mock_parse_args.return_value = MagicMock(
            input_path="custom_in", output_path="custom_out",
            max_pages=None, start_page=None, skip_epub=True, skip_md=True
        )

        pdf_mock = MagicMock()
        self.mock_add_queue.return_value = [pdf_mock]

        with patch.object(Path, 'exists', return_value=True):
            self.main_module.main()

        self.mock_convert_pdf.assert_not_called()
        self.mock_convert_epub.assert_not_called()

    def test_main_skip_md_missing_dir(self):
        self.mock_parse_args.return_value = MagicMock(
            input_path="custom_in", output_path="custom_out",
            max_pages=None, start_page=None, skip_epub=False, skip_md=True
        )

        pdf_mock = MagicMock()
        self.mock_add_queue.return_value = [pdf_mock]

        with patch.object(Path, 'exists', return_value=False):
            self.main_module.main()

        self.mock_convert_pdf.assert_not_called()
        self.mock_convert_epub.assert_not_called()

    def test_main_exception_handling(self):
        self.mock_parse_args.return_value = MagicMock(
            input_path="custom_in", output_path="custom_out",
            max_pages=None, start_page=None, skip_epub=False, skip_md=False
        )

        pdf_mock1 = MagicMock()
        pdf_mock1.name = "fail.pdf"
        pdf_mock2 = MagicMock()
        pdf_mock2.name = "success.pdf"
        self.mock_add_queue.return_value = [pdf_mock1, pdf_mock2]

        self.mock_convert_pdf.side_effect = [Exception("Conversion failed"), None]

        self.main_module.main()

        self.assertEqual(self.mock_convert_pdf.call_count, 2)
        # Should continue to the second pdf and process it successfully
        self.assertEqual(self.mock_convert_epub.call_count, 1)

if __name__ == '__main__':
    unittest.main()
