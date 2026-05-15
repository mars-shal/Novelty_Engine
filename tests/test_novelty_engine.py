import pytest

from controllers.novelty_engine import NoveltyEngine, SearchResult


@pytest.fixture
def mock_embed():
    return lambda text: [0.1] * 384


@pytest.fixture
def engine(mock_embed):
    return NoveltyEngine(embedding_function=mock_embed)


class TestCosineSimilarity:
    def test_identical_vectors(self):
        a = [1.0, 2.0, 3.0]
        b = [1.0, 2.0, 3.0]
        assert NoveltyEngine.cosine_similarity(a, b) == pytest.approx(1.0)

    def test_perpendicular_vectors(self):
        a = [1.0, 0.0]
        b = [0.0, 1.0]
        assert NoveltyEngine.cosine_similarity(a, b) == pytest.approx(0.0)

    def test_zero_vector(self):
        a = [0.0, 0.0]
        b = [1.0, 2.0]
        assert NoveltyEngine.cosine_similarity(a, b) == 0.0

    def test_dimension_mismatch(self):
        with pytest.raises(ValueError):
            NoveltyEngine.cosine_similarity([1.0], [1.0, 2.0])


class TestGetNoveltyLevel:
    @pytest.mark.parametrize("score,expected", [
        (0, "Very low novelty"),
        (20, "Very low novelty"),
        (21, "Low novelty"),
        (40, "Low novelty"),
        (41, "Moderate novelty"),
        (60, "Moderate novelty"),
        (61, "High novelty"),
        (80, "High novelty"),
        (81, "Very high novelty"),
        (100, "Very high novelty"),
    ])
    def test_boundaries(self, score, expected):
        assert NoveltyEngine._get_novelty_level(score) == expected


class TestBuildProjectText:
    def test_title_and_description(self):
        result = NoveltyEngine.build_project_text("My Project", "A description")
        assert result == "My Project. A description"

    def test_with_department(self):
        result = NoveltyEngine.build_project_text("My Project", "A description", department="CS")
        assert "Department: CS" in result

    def test_with_tags(self):
        result = NoveltyEngine.build_project_text("My Project", "A description", tags=["AI", "ML"])
        assert "Keywords: AI, ML" in result

    def test_all_fields(self):
        result = NoveltyEngine.build_project_text("My Project", "A description", department="CS", tags=["AI"])
        assert "Department: CS" in result
        assert "Keywords: AI" in result

    def test_no_optional_fields(self):
        result = NoveltyEngine.build_project_text("Title", "")
        assert result == "Title. "

    def test_none_department(self):
        result = NoveltyEngine.build_project_text("Title", "Desc", department=None)
        assert "Department:" not in result

    def test_empty_tags(self):
        result = NoveltyEngine.build_project_text("Title", "Desc", tags=[])
        assert "Keywords:" not in result


class TestSimpleKeywords:
    def test_basic_extraction(self):
        result = NoveltyEngine._simple_keywords("Machine Learning", "Study of algorithms")
        assert "machine" in result
        assert "learning" in result
        assert "algorithms" in result

    def test_short_words_filtered(self):
        result = NoveltyEngine._simple_keywords("A B CDE", "F G HIJ")
        assert "cde" in result
        assert "hij" in result

    def test_deduplication(self):
        result = NoveltyEngine._simple_keywords("Test Test", "test")
        assert result.count("test") == 1

    def test_max_ten_keywords(self):
        text = "one two three four five six seven eight nine ten eleven"
        result = NoveltyEngine._simple_keywords(text, "twelve thirteen fourteen fifteen")
        assert len(result) <= 10


class TestCalculateSemanticNovelty:
    def test_empty_matches(self, engine):
        sim, nov = engine.calculate_semantic_novelty([])
        assert sim == 0.0
        assert nov == 1.0

    def test_populated_matches(self, engine):
        matches = [
            SearchResult(id="1", title="A", department=None, tags=[], similarity=0.8),
            SearchResult(id="2", title="B", department=None, tags=[], similarity=0.6),
        ]
        sim, nov = engine.calculate_semantic_novelty(matches)
        assert 0 < sim < 1
        assert 0 < nov < 1
        assert sim == pytest.approx(1.0 - nov)


class TestCalculateTagSimilarity:
    def test_empty_input_tags(self, engine):
        sim, matched = engine.calculate_tag_similarity([], [])
        assert sim == 0.0
        assert matched == []

    def test_empty_matches(self, engine):
        sim, matched = engine.calculate_tag_similarity(["AI"], [])
        assert sim == 0.0
        assert matched == []

    def test_exact_match(self, engine):
        matches = [
            SearchResult(id="1", title="A", department=None, tags=["AI", "ML"], similarity=0.5),
        ]
        sim, matched = engine.calculate_tag_similarity(["AI"], matches)
        assert sim == 1.0
        assert "AI" in matched

    def test_no_match(self, engine):
        matches = [
            SearchResult(id="1", title="A", department=None, tags=["Physics"], similarity=0.5),
        ]
        sim, matched = engine.calculate_tag_similarity(["AI"], matches)
        assert sim == 0.0
        assert matched == []


class TestCalculateConfidence:
    def test_empty_title_and_description(self, engine):
        assert engine.calculate_confidence("", "", []) == 0.0

    def test_empty_matches(self, engine):
        conf = engine.calculate_confidence("Test", "Description", [])
        assert isinstance(conf, float)
        assert 0 <= conf <= 1

    def test_populated_inputs(self, engine):
        matches = [
            SearchResult(id="1", title="A", department=None, tags=[], similarity=0.8),
            SearchResult(id="2", title="B", department=None, tags=[], similarity=0.4),
        ]
        conf = engine.calculate_confidence("Test Title", "A description " * 50, matches)
        assert 0 <= conf <= 1


class TestGenerateKeywords:
    def test_with_user_tags(self, engine):
        result = engine.generate_keywords("Title", "Desc", user_tags=["AI", "ML"])
        assert result == ["AI", "ML"]

    def test_without_generator_uses_simple_keywords(self, engine):
        result = engine.generate_keywords("Machine Learning", "Deep neural networks")
        assert isinstance(result, list)
        assert len(result) > 0
        assert "machine" in result
