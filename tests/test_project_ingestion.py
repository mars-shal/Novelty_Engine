import pytest

from utils.hash_utils import hash_text, hash_file


class TestHashText:
    def test_basic_smoke(self):
        result = hash_text("hello")
        assert isinstance(result, str)
        assert len(result) == 64

    def test_empty_string(self):
        assert isinstance(hash_text(""), str)


class TestHashFile:
    def test_basic_smoke(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("hello world")
        result = hash_file(str(f))
        assert isinstance(result, str)
        assert len(result) == 64

    def test_nonexistent_file(self):
        with pytest.raises(RuntimeError):
            hash_file("/nonexistent/file.txt")
