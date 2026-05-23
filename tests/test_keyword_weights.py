import pytest

from utils.keyword_weights import (
    keyword_weight,
    classify_keyword,
    average_weight,
    weighted_keyword_overlap,
    GENERIC,
    CONTEXT,
    TECHNICAL,
)


class TestKeywordWeight:
    def test_generic_weight(self):
        assert keyword_weight("system") == 0.1

    def test_context_weight(self):
        assert keyword_weight("campus") == 0.3

    def test_technical_weight(self):
        assert keyword_weight("biometric") == 0.8

    def test_core_weight(self):
        assert keyword_weight("biochemistry") == 1.0

    def test_case_insensitive(self):
        assert keyword_weight("System") == 0.1
        assert keyword_weight("CAMPUS") == 0.3

    def test_empty_string(self):
        assert keyword_weight("") == 1.0


class TestClassifyKeyword:
    def test_generic(self):
        assert classify_keyword("platform") == "generic"

    def test_context(self):
        assert classify_keyword("university") == "context"

    def test_technical(self):
        assert classify_keyword("blockchain") == "technical"

    def test_core(self):
        assert classify_keyword("photosynthesis") == "core"


class TestAverageWeight:
    def test_empty_list(self):
        assert average_weight([]) == 1.0

    def test_all_generic(self):
        assert average_weight(["system", "platform"]) == 0.1

    def test_all_core(self):
        assert average_weight(["photosynthesis", "biochemistry"]) == 1.0

    def test_mixed(self):
        avg = average_weight(["system", "campus", "biometric"])
        expected = (0.1 + 0.3 + 0.8) / 3
        assert avg == pytest.approx(expected)


class TestWeightedKeywordOverlap:
    def test_empty_input(self):
        assert weighted_keyword_overlap([], ["a", "b"]) == 0.0

    def test_no_overlap(self):
        assert weighted_keyword_overlap(["biometric"], ["campus"]) == 0.0

    def test_full_overlap(self):
        assert weighted_keyword_overlap(["biometric"], ["biometric"]) == 1.0

    def test_partial_overlap_weighted(self):
        result = weighted_keyword_overlap(
            ["system", "biometric"],
            ["system", "campus"],
        )
        assert 0 < result < 1

    def test_case_insensitive(self):
        assert weighted_keyword_overlap(["SYSTEM"], ["system"]) == 1.0
