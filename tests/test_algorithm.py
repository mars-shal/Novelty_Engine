import pytest

from utils.algorithm import Algorithm


class TestAlgorithm:
    @pytest.fixture
    def algo(self):
        return Algorithm()

    def test_popularity_normal(self, algo):
        assert algo.popularity(5, 10) == 0.5

    def test_popularity_zero_division(self, algo):
        assert algo.popularity(5, 0) == 0.0

    def test_tagScore_normal(self, algo):
        result = algo.tagScore(5, 3, 0.5)
        assert isinstance(result, float)

    def test_tagScore_zero_n_tags(self, algo):
        assert algo.tagScore(0, 3, 0.5) == 0.0

    def test_tagScore_zero_n_matches(self, algo):
        assert algo.tagScore(5, 0, 0.5) == 0.0

    def test_tagScore_zero_popularity(self, algo):
        assert algo.tagScore(5, 3, 0.0) == 0.0

    def test_averageTagScore_empty(self, algo):
        assert algo.averageTagScore([], [], []) == 0.0

    def test_averageTagScore_normal(self, algo):
        n_tags = [("a", 5), ("b", 3)]
        n_matches = [("a", 3), ("b", 2)]
        popularity = [("a", 0.5), ("b", 0.6)]
        result = algo.averageTagScore(n_tags, n_matches, popularity)
        assert isinstance(result, float)

    def test_similarityNovelty_normal(self, algo):
        assert algo.similarityNovelty(0.5) == 2.0

    def test_similarityNovelty_zero(self, algo):
        assert algo.similarityNovelty(0) == float("inf")

    def test_noveltyScore_normal(self, algo):
        assert algo.noveltyScore(50, 60, 70) == 60.0

    def test_noveltyScore_empty(self, algo):
        assert algo.noveltyScore() == 0.0

    def test_noveltyScore_single(self, algo):
        assert algo.noveltyScore(42.5) == 42.5

    def test_noveltyScore_rounding(self, algo):
        assert algo.noveltyScore(1.0 / 3.0) == 0.33
