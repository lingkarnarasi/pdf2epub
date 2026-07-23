import pytest
from pathlib import Path
from PIL import Image
import io
from modules.pdf2md import save_images

@pytest.fixture
def temp_dir(tmp_path):
    """Fixture to provide a temporary directory for output."""
    return tmp_path / "output_images"

@pytest.fixture
def mock_image():
    """Create a simple PIL Image in memory for testing."""
    img = Image.new('RGB', (10, 10), color='red')
    return img

@pytest.fixture
def mock_image_bytes(mock_image):
    """Create raw bytes of a valid image."""
    img_byte_arr = io.BytesIO()
    mock_image.save(img_byte_arr, format='PNG')
    return img_byte_arr.getvalue()

@pytest.fixture
def mock_image_path(tmp_path, mock_image):
    """Create a real image file on disk and return its path."""
    path = tmp_path / "mock_test_image.png"
    mock_image.save(path)
    return str(path)


def test_save_images_empty_dict(temp_dir, capsys):
    """Test behavior when an empty dictionary is provided."""
    save_images({}, temp_dir)

    captured = capsys.readouterr()
    assert "No images found in document" in captured.out
    assert not temp_dir.exists()


def test_save_images_pil_image(temp_dir, mock_image, capsys):
    """Test saving a PIL Image instance."""
    images = {"test1.png": mock_image}

    save_images(images, temp_dir)

    captured = capsys.readouterr()
    assert temp_dir.exists()
    assert (temp_dir / "test1.png").exists()
    assert "Successfully saved 1 images to:" in captured.out


def test_save_images_bytes(temp_dir, mock_image_bytes, capsys):
    """Test saving raw image bytes."""
    images = {"test2.png": mock_image_bytes}

    save_images(images, temp_dir)

    captured = capsys.readouterr()
    assert temp_dir.exists()
    assert (temp_dir / "test2.png").exists()
    assert "Successfully saved 1 images to:" in captured.out


def test_save_images_string_path(temp_dir, mock_image_path, capsys):
    """Test saving an image from a string filepath."""
    images = {"test3.png": mock_image_path}

    save_images(images, temp_dir)

    captured = capsys.readouterr()
    assert temp_dir.exists()
    assert (temp_dir / "test3.png").exists()
    assert "Successfully saved 1 images to:" in captured.out


def test_save_images_string_path_not_exists(temp_dir, capsys):
    """Test handling of a string path that does not exist."""
    images = {"test4.png": "/fake/path/does/not/exist.png"}

    save_images(images, temp_dir)

    captured = capsys.readouterr()
    assert temp_dir.exists()
    assert not (temp_dir / "test4.png").exists()
    assert "Image path does not exist:" in captured.out
    assert "No valid images were found to save" in captured.out


def test_save_images_unsupported_type(temp_dir, capsys):
    """Test handling of unsupported data types."""
    images = {"test5.png": 12345}

    save_images(images, temp_dir)

    captured = capsys.readouterr()
    assert temp_dir.exists()
    assert not (temp_dir / "test5.png").exists()
    assert "Unsupported image data type for test5.png: <class 'int'>" in captured.out
    assert "No valid images were found to save" in captured.out


def test_save_images_none_or_empty(temp_dir, capsys):
    """Test handling of None or empty values in the image dictionary."""
    images = {
        "test_none.png": None,
        "test_empty.png": ""
    }

    save_images(images, temp_dir)

    captured = capsys.readouterr()
    assert temp_dir.exists()
    assert not (temp_dir / "test_none.png").exists()
    assert not (temp_dir / "test_empty.png").exists()
    assert "No valid images were found to save" in captured.out


def test_save_images_exception_handling(temp_dir, capsys):
    """Test exception handling for invalid byte data (which throws on Image.open)."""
    images = {"bad_bytes.png": b"not real image bytes"}

    save_images(images, temp_dir)

    captured = capsys.readouterr()
    assert temp_dir.exists()
    assert not (temp_dir / "bad_bytes.png").exists()
    assert "Error saving image bad_bytes.png:" in captured.out
    assert "No valid images were found to save" in captured.out
