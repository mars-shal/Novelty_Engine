from utils.hash_utils import hash_text, hash_title


class TestHashText:
    def test_basic_hash(self):
        result = hash_text("hello")
        assert isinstance(result, str)
        assert len(result) == 64

    def test_different_inputs_different_hashes(self):
        assert hash_text("hello") != hash_text("world")

    def test_same_input_same_hash(self):
        assert hash_text("hello") == hash_text("hello")

    def test_empty_string(self):
        assert isinstance(hash_text(""), str)
        assert len(hash_text("")) == 64


class TestHashTitle:
    def test_same_title_same_hash(self):
        assert hash_title("Hello World") == hash_title("Hello World")

    def test_case_normalization(self):
        assert hash_title("Hello World") == hash_title("hello world")

    def test_space_normalization(self):
        assert hash_title("Hello   World") == hash_title("Hello World")

    def test_trailing_punctuation_stripped(self):
        assert hash_title("Hello World.") == hash_title("Hello World")
        assert hash_title("Hello World!") == hash_title("Hello World")
        assert hash_title("Hello World?") == hash_title("Hello World")

    def test_leading_trailing_spaces(self):
        assert hash_title("  Hello World  ") == hash_title("Hello World")

    def test_different_titles_different_hashes(self):
        assert hash_title("Hello World") != hash_title("Goodbye World")
