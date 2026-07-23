import sys
from unittest.mock import MagicMock
sys.modules["marker"] = MagicMock()
sys.modules["marker.models"] = MagicMock()
sys.modules["marker.converters"] = MagicMock()
sys.modules["marker.converters.pdf"] = MagicMock()

import unittest
from unittest.mock import patch, MagicMock, call
from pathlib import Path
import sys
import io
from PIL import Image

# Import the functions to test
from modules.pdf2md import (
    get_default_output_dir,
    get_default_input_dir,
    save_images,
    add_pdfs_to_queue,
)

class TestPdf2Md(unittest.TestCase):

    def test_get_default_output_dir(self):
        input_path = Path("/tmp/myfolder/myfile.pdf")
        expected_output_dir = Path("/tmp/myfolder/myfile")
        self.assertEqual(get_default_output_dir(input_path), expected_output_dir)

    @patch('modules.pdf2md.Path.cwd')
    def test_get_default_input_dir(self, mock_cwd):
        mock_cwd.return_value = Path("/my/cwd")

        # Since get_default_input_dir creates input_dir, we mock mkdir on Path
        with patch.object(Path, 'mkdir') as mock_mkdir:
            result = get_default_input_dir()
            self.assertEqual(result, Path("/my/cwd/input"))
            mock_mkdir.assert_called_once_with(exist_ok=True)

    @patch('modules.pdf2md.sys.exit')
    @patch('modules.pdf2md.Path.is_dir')
    @patch('modules.pdf2md.Path.glob')
    def test_add_pdfs_to_queue_dir_with_pdfs(self, mock_glob, mock_is_dir, mock_sys_exit):
        mock_is_dir.return_value = True
        mock_glob.return_value = [Path("file1.pdf"), Path("file2.pdf")]

        input_path = Path("/my/dir")
        result = add_pdfs_to_queue(input_path)

        self.assertEqual(result, [Path("file1.pdf"), Path("file2.pdf")])
        mock_sys_exit.assert_not_called()

    @patch('modules.pdf2md.sys.exit')
    @patch('modules.pdf2md.Path.is_dir')
    @patch('modules.pdf2md.Path.glob')
    def test_add_pdfs_to_queue_empty_dir(self, mock_glob, mock_is_dir, mock_sys_exit):
        mock_is_dir.return_value = True
        mock_glob.return_value = []

        input_path = Path("/my/empty/dir")
        add_pdfs_to_queue(input_path)

        mock_sys_exit.assert_called_once_with(1)

    @patch('modules.pdf2md.sys.exit')
    @patch('modules.pdf2md.Path.is_dir')
    @patch('modules.pdf2md.Path.is_file')
    def test_add_pdfs_to_queue_nonexistent_file(self, mock_is_file, mock_is_dir, mock_sys_exit):
        mock_is_dir.return_value = False
        mock_is_file.return_value = False

        input_path = Path("/my/nonexistent.pdf")
        add_pdfs_to_queue(input_path)

        mock_sys_exit.assert_called_once_with(1)

    @patch('modules.pdf2md.sys.exit')
    @patch('modules.pdf2md.Path.is_dir')
    @patch('modules.pdf2md.Path.is_file')
    def test_add_pdfs_to_queue_invalid_extension(self, mock_is_file, mock_is_dir, mock_sys_exit):
        mock_is_dir.return_value = False
        mock_is_file.return_value = True

        input_path = Path("/my/file.txt")
        add_pdfs_to_queue(input_path)

        mock_sys_exit.assert_called_once_with(1)

    @patch('modules.pdf2md.sys.exit')
    @patch('modules.pdf2md.Path.is_dir')
    @patch('modules.pdf2md.Path.is_file')
    def test_add_pdfs_to_queue_valid_file(self, mock_is_file, mock_is_dir, mock_sys_exit):
        mock_is_dir.return_value = False
        mock_is_file.return_value = True

        input_path = Path("/my/file.pdf")
        result = add_pdfs_to_queue(input_path)

        self.assertEqual(result, [Path("/my/file.pdf")])
        mock_sys_exit.assert_not_called()

    @patch('modules.pdf2md.Path.mkdir')
    def test_save_images_empty_dict(self, mock_mkdir):
        save_images({}, Path("/out/images"))
        mock_mkdir.assert_not_called()

    @patch('modules.pdf2md.Path.mkdir')
    def test_save_images_pil_image(self, mock_mkdir):
        img_mock = MagicMock(spec=Image.Image)
        images = {"test.png": img_mock}

        image_dir = Path("/out/images")
        save_images(images, image_dir)

        mock_mkdir.assert_called_once_with(exist_ok=True)
        img_mock.save.assert_called_once_with(image_dir / "test.png")

    @patch('modules.pdf2md.Path.mkdir')
    @patch('modules.pdf2md.Image.open')
    def test_save_images_bytes(self, mock_image_open, mock_mkdir):
        img_mock = MagicMock()
        mock_image_open.return_value = img_mock

        images = {"test.jpg": b"fakeimagebytes"}
        image_dir = Path("/out/images")
        save_images(images, image_dir)

        mock_mkdir.assert_called_once_with(exist_ok=True)
        mock_image_open.assert_called_once()
        img_mock.save.assert_called_once_with(image_dir / "test.jpg")

    @patch('modules.pdf2md.Path.mkdir')
    @patch('modules.pdf2md.Path.exists')
    @patch('modules.pdf2md.Image.open')
    def test_save_images_filepath(self, mock_image_open, mock_exists, mock_mkdir):
        img_mock = MagicMock()
        mock_image_open.return_value = img_mock
        mock_exists.return_value = True

        images = {"test.webp": "/path/to/existing/image.webp"}
        image_dir = Path("/out/images")
        save_images(images, image_dir)

        mock_mkdir.assert_called_once_with(exist_ok=True)
        mock_exists.assert_called_once()
        mock_image_open.assert_called_once_with("/path/to/existing/image.webp")
        img_mock.save.assert_called_once_with(image_dir / "test.webp")

    @patch('modules.pdf2md.Path.mkdir')
    @patch('modules.pdf2md.Path.exists')
    @patch('modules.pdf2md.Image.open')
    def test_save_images_filepath_not_exists(self, mock_image_open, mock_exists, mock_mkdir):
        mock_exists.return_value = False

        images = {"test.webp": "/path/to/nonexistent/image.webp"}
        image_dir = Path("/out/images")
        save_images(images, image_dir)

        mock_mkdir.assert_called_once_with(exist_ok=True)
        mock_exists.assert_called_once()
        mock_image_open.assert_not_called()

    @patch('modules.pdf2md.Path.mkdir')
    def test_save_images_unsupported_type(self, mock_mkdir):
        images = {"test.txt": 12345} # Unsupported int type
        image_dir = Path("/out/images")

        # Should not raise exception
        save_images(images, image_dir)

        mock_mkdir.assert_called_once_with(exist_ok=True)

    @patch('modules.pdf2md.Path.mkdir')
    def test_save_images_none_value(self, mock_mkdir):
        images = {"test.png": None}
        image_dir = Path("/out/images")

        save_images(images, image_dir)

        mock_mkdir.assert_called_once_with(exist_ok=True)

if __name__ == '__main__':
    unittest.main()