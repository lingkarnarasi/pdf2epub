import os
import pytest
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

from pipeline import extract_all_images

def test_extract_all_images(tmp_path):
    """
    Test that extract_all_images correctly extracts embedded images from a PDF
    and saves them to the given directory.
    """
    test_pdf = tmp_path / "test_extract.pdf"
    test_dir = tmp_path / "test_extract_images"
    img_path = tmp_path / "test_dummy_img.jpg"

    # 1. Create a dummy image.
    # Must be large enough to pass the w * h >= 50000 filter in the extraction code.
    img = Image.new("RGB", (400, 400), color="blue")
    img.save(img_path, "JPEG")

    # 2. Create a dummy PDF with the image on the second page
    c = canvas.Canvas(str(test_pdf), pagesize=letter)

    # Page 1 (index 0): text only
    c.drawString(100, 750, "Test Page 1")
    c.showPage()

    # Page 2 (index 1): text and image
    c.drawString(100, 750, "Test Page 2 with image")
    c.drawImage(str(img_path), 100, 500, width=400, height=400)
    c.showPage()
    c.save()

    # 3. Run extract_all_images
    result = extract_all_images(test_pdf, test_dir)

    # 4. Verify results
    # The docstring explicitly states it returns list of dict: [{'name': 'img1.png', 'page': 1}, ...]
    assert isinstance(result, list)
    assert len(result) == 1

    # Image should be on page index 1
    assert isinstance(result[0], dict)
    assert result[0]['page'] == 1

    extracted_file_name = result[0]['name']
    assert extracted_file_name == "img_p002.jpg"

    # Verify the image was written to disk
    extracted_file_path = test_dir / extracted_file_name
    assert extracted_file_path.exists()
    assert extracted_file_path.is_file()

    # Quick check on the extracted image properties
    extracted_img = Image.open(extracted_file_path)
    # The extracted image size will be the original size of the PIL image
    assert extracted_img.size == (400, 400)
