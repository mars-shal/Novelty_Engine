import pytest

from utils.project_parser import (
    _extract_title_from_mixed_text,
    _title_only,
    _get_name_set,
    _is_mostly_keywords,
    parse_project_records,
)


class TestExtractTitleFromMixedText:
    def test_clean_title(self):
        assert _extract_title_from_mixed_text("Machine Learning") == "Machine Learning"

    def test_trailing_bells_university(self):
        result = _extract_title_from_mixed_text("Machine Learning Bells University")
        assert result == "Machine Learning"

    def test_trailing_extra_content(self):
        assert _extract_title_from_mixed_text("Title with extra,  ") == "Title with extra"

    def test_messy_multiple_spaces(self):
        assert _extract_title_from_mixed_text("Title    with   spaces") == "Title with spaces"

    def test_empty_string(self):
        assert _extract_title_from_mixed_text("") == ""

    def test_leading_trailing_whitespace(self):
        assert _extract_title_from_mixed_text("  Title  ") == "Title"


class TestTitleOnly:
    def test_returns_title_and_empty_keywords(self):
        title, keywords = _title_only("Machine Learning Project")
        assert isinstance(title, str)
        assert keywords == []

    def test_cleans_title(self):
        title, keywords = _title_only("Machine Learning Bells University")
        assert "Bells University" not in title


class TestGetNameSet:
    def test_returns_large_set(self):
        names = _get_name_set()
        assert isinstance(names, set)
        assert len(names) > 50


class TestIsMostlyKeywords:
    def test_two_short_parts(self):
        assert _is_mostly_keywords("AI, ML") is True

    def test_multiple_parts(self):
        assert _is_mostly_keywords("AI, ML, NLP, Computer Vision") is True

    def test_single_part(self):
        assert _is_mostly_keywords("AI") is False

    def test_long_parts(self):
        assert _is_mostly_keywords("A very long phrase with many words, ML") is False


class TestParseProjectRecords:
    def test_empty_text_returns_empty_list(self):
        assert parse_project_records("") == []

    def test_whitespace_text_returns_empty_list(self):
        assert parse_project_records("   ") == []
