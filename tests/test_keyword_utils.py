from utils.keyword_utils import normalize_title, normalize_keywords, build_embedding_text


class TestNormalizeTitle:
    def test_empty_string(self):
        assert normalize_title("") == ""

    def test_whitespace_only(self):
        assert normalize_title("   ") == ""

    def test_leading_trailing_spaces(self):
        assert normalize_title("  Hello World  ") == "hello world"

    def test_multiple_spaces(self):
        assert normalize_title("Hello    World") == "hello world"

    def test_punctuation_stripping(self):
        assert normalize_title("Hello World!") == "hello world"
        assert normalize_title("Hello World.") == "hello world"
        assert normalize_title("Hello World;") == "hello world"
        assert normalize_title("Hello World:") == "hello world"

    def test_case_normalization(self):
        assert normalize_title("HELLO WORLD") == "hello world"
        assert normalize_title("Hello World") == "hello world"

    def test_mixed_punctuation_and_case(self):
        assert normalize_title("  Machine Learning for NLP!  ") == "machine learning for nlp"


class TestNormalizeKeywords:
    def test_empty_string(self):
        assert normalize_keywords("") == []

    def test_whitespace_string(self):
        assert normalize_keywords("   ") == []

    def test_comma_separated(self):
        assert normalize_keywords("AI, ML, NLP") == ["ai", "ml", "nlp"]

    def test_semicolon_separated(self):
        assert normalize_keywords("AI; ML; NLP") == ["ai", "ml", "nlp"]

    def test_pipe_separated(self):
        assert normalize_keywords("AI | ML | NLP") == ["ai", "ml", "nlp"]

    def test_list_input(self):
        assert normalize_keywords(["AI", "ML", "NLP"]) == ["ai", "ml", "nlp"]

    def test_list_input_with_spaces(self):
        assert normalize_keywords([" AI ", " ML ", " NLP "]) == ["ai", "ml", "nlp"]

    def test_deduplication(self):
        assert normalize_keywords("AI, ML, AI, NLP") == ["ai", "ml", "nlp"]

    def test_single_char_filtered(self):
        assert normalize_keywords("a, AI") == ["ai"]


class TestBuildEmbeddingText:
    def test_title_only(self):
        assert build_embedding_text("Hello World", []) == "Hello World"

    def test_title_with_keywords(self):
        result = build_embedding_text("Hello World", ["ai", "ml"])
        assert result == "Title: Hello World\nKeywords: ai, ml"

    def test_empty_title_with_keywords(self):
        result = build_embedding_text("", ["ai", "ml"])
        assert result == "Title: \nKeywords: ai, ml"

    def test_title_with_empty_keywords(self):
        assert build_embedding_text("Hello World", []) == "Hello World"
