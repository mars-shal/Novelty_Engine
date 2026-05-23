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

    def test_tagScore_none_in_db(self, algo):
        result = algo.tagScore(0, 100)
        assert result == 1.0

    def test_tagScore_all_match(self, algo):
        result = algo.tagScore(100, 100)
        assert result == 0.0

    def test_tagScore_partial(self, algo):
        result = algo.tagScore(30, 100)
        assert result == pytest.approx(0.7071, rel=1e-3)

    def test_tagScore_zero_total(self, algo):
        assert algo.tagScore(5, 0) == 1.0

    def test_averageTagScore_empty(self, algo):
        assert algo.averageTagScore([]) == 0.0

    def test_averageTagScore_normal(self, algo):
        result = algo.averageTagScore([0.8, 0.6, 0.4])
        assert result == pytest.approx(0.6)

    def test_weighted_tagScore_rare_tag(self, algo):
        result = algo.weighted_tagScore(2, 100, "biometric")
        assert isinstance(result, float)
        assert result > 0

    def test_similarityNovelty_normal(self, algo):
        assert algo.similarityNovelty(0.5) == 0.5

    def test_similarityNovelty_one(self, algo):
        assert algo.similarityNovelty(1.0) == 0.0

    def test_similarityNovelty_zero(self, algo):
        assert algo.similarityNovelty(0.0) == 1.0

    def test_noveltyScore_normal(self, algo):
        assert algo.noveltyScore(50, 60, 70) == 60.0

    def test_noveltyScore_empty(self, algo):
        assert algo.noveltyScore() == 0.0

    def test_noveltyScore_single(self, algo):
        assert algo.noveltyScore(42.5) == 42.5

    def test_noveltyScore_rounding(self, algo):
        assert algo.noveltyScore(1.0 / 3.0) == 0.33
