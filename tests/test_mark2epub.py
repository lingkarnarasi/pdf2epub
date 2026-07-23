import os
import tempfile
import unittest
from modules.mark2epub import get_all_filenames

class TestGetAllFilenames(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.dir_path = self.temp_dir.name

        # Create some files
        self.file1 = os.path.join(self.dir_path, "file1.txt")
        self.file2 = os.path.join(self.dir_path, "file2.md")
        self.file3 = os.path.join(self.dir_path, "image.png")

        # Create a subdirectory
        self.sub_dir = os.path.join(self.dir_path, "sub")
        os.makedirs(self.sub_dir)

        self.file4 = os.path.join(self.sub_dir, "file4.txt")
        self.file5 = os.path.join(self.sub_dir, "file5.jpg")

        for f in [self.file1, self.file2, self.file3, self.file4, self.file5]:
            with open(f, "w") as fp:
                fp.write("dummy")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_no_extensions(self):
        """Test with no extensions provided (should return all files)."""
        expected = sorted([self.file1, self.file2, self.file3, self.file4, self.file5])
        result = get_all_filenames(self.dir_path)
        self.assertEqual(result, expected)

    def test_with_extensions(self):
        """Test with specific extensions."""
        expected = sorted([self.file1, self.file4])
        result = get_all_filenames(self.dir_path, extensions=[".txt"])
        self.assertEqual(result, expected)

    def test_multiple_extensions(self):
        """Test with multiple specific extensions."""
        expected = sorted([self.file3, self.file5])
        result = get_all_filenames(self.dir_path, extensions=[".png", ".jpg"])
        self.assertEqual(result, expected)

    def test_extensions_without_dot(self):
        """Test extensions provided without the leading dot."""
        expected = sorted([self.file3, self.file5])
        result = get_all_filenames(self.dir_path, extensions=["png", "jpg"])
        self.assertEqual(result, expected)

    def test_empty_directory(self):
        """Test with an empty directory."""
        with tempfile.TemporaryDirectory() as empty_dir:
            result = get_all_filenames(empty_dir)
            self.assertEqual(result, [])

    def test_nonexistent_directory(self):
        """Test with a directory that does not exist."""
        result = get_all_filenames(os.path.join(self.dir_path, "nonexistent"))
        self.assertEqual(result, [])

if __name__ == '__main__':
    unittest.main()
