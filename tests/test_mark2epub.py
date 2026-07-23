import os
import pytest
import tempfile
from modules.mark2epub import get_all_filenames

def test_get_all_filenames_dir_not_exists():
    assert get_all_filenames("non_existent_directory", ["txt"]) == []

def test_get_all_filenames_empty_dir():
    with tempfile.TemporaryDirectory() as temp_dir:
        assert get_all_filenames(temp_dir, ["txt"]) == []

def test_get_all_filenames_no_extensions():
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create some files
        file1 = os.path.join(temp_dir, "test1.txt")
        file2 = os.path.join(temp_dir, "test2.md")
        with open(file1, "w") as f: f.write("test")
        with open(file2, "w") as f: f.write("test")

        result = get_all_filenames(temp_dir)
        assert len(result) == 2
        assert sorted(result) == [file1, file2]

def test_get_all_filenames_with_extensions():
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create some files
        file1 = os.path.join(temp_dir, "test1.txt")
        file2 = os.path.join(temp_dir, "test2.md")
        file3 = os.path.join(temp_dir, "test3.txt")
        with open(file1, "w") as f: f.write("test")
        with open(file2, "w") as f: f.write("test")
        with open(file3, "w") as f: f.write("test")

        result = get_all_filenames(temp_dir, ["txt"])
        assert len(result) == 2
        assert sorted(result) == [file1, file3]

def test_get_all_filenames_subdirs():
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create subdirectories and files
        subdir = os.path.join(temp_dir, "subdir")
        os.makedirs(subdir)

        file1 = os.path.join(temp_dir, "test1.txt")
        file2 = os.path.join(subdir, "test2.md")
        file3 = os.path.join(subdir, "test3.txt")

        with open(file1, "w") as f: f.write("test")
        with open(file2, "w") as f: f.write("test")
        with open(file3, "w") as f: f.write("test")

        result = get_all_filenames(temp_dir, ["txt"])
        assert len(result) == 2
        assert sorted(result) == sorted([file1, file3])

def test_get_all_filenames_multiple_extensions():
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create some files
        file1 = os.path.join(temp_dir, "test1.jpg")
        file2 = os.path.join(temp_dir, "test2.png")
        file3 = os.path.join(temp_dir, "test3.txt")
        with open(file1, "w") as f: f.write("test")
        with open(file2, "w") as f: f.write("test")
        with open(file3, "w") as f: f.write("test")

        result = get_all_filenames(temp_dir, ["jpg", "png"])
        assert len(result) == 2
        assert sorted(result) == sorted([file1, file2])
