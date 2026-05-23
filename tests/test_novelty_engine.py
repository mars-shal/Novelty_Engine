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
        (0, "Derivative"),
        (20, "Derivative"),
        (25, "Derivative"),
        (26, "Incremental"),
        (40, "Incremental"),
        (50, "Incremental"),
        (51, "Disruptive"),
        (60, "Disruptive"),
        (75, "Disruptive"),
        (76, "Transformative"),
        (90, "Transformative"),
        (100, "Transformative"),
    ])
    def test_boundaries(self, score, expected):
        assert NoveltyEngine._get_novelty_level(score) == expected


class TestBuildProjectText:
    def test_title_and_description(self):
        result = NoveltyEngine.build_project_text("My Project", "A description")
        assert result == "My Project. A description"

    def test_with_tags(self):
        result = NoveltyEngine.build_project_text("My Project", "A description", tags=["AI", "ML"])
        assert "Keywords: AI, ML" in result

    def test_no_optional_fields(self):
        result = NoveltyEngine.build_project_text("Title", "")
        assert result == "Title. "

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
            SearchResult(id="1", title="A", tags=[], similarity=0.8),
            SearchResult(id="2", title="B", tags=[], similarity=0.6),
        ]
        sim, nov = engine.calculate_semantic_novelty(matches)
        assert 0 < sim < 1
        assert 0 < nov < 1
        assert sim == pytest.approx(1.0 - nov)


class TestCalculateTagSimilarity:
    def test_empty_input_tags(self, engine):
        sim, matched, breakdown, vec_sim = engine.calculate_tag_similarity([], [])
        assert sim == 0.0
        assert matched == []
        assert breakdown == []
        assert vec_sim == 0.0

    def test_empty_matches(self, engine):
        sim, matched, breakdown, vec_sim = engine.calculate_tag_similarity(["AI"], [])
        assert sim == 0.0
        assert matched == []
        assert breakdown == []
        assert vec_sim == 0.0

    def test_exact_match(self, engine):
        matches = [
            SearchResult(id="1", title="A", tags=["AI", "ML"], similarity=0.5),
        ]
        sim, matched, breakdown, vec_sim = engine.calculate_tag_similarity(["AI"], matches)
        assert matched[0]["generated_keyword"] == "AI"
        assert matched[0]["matched_tag"] == "ai"
        assert len(breakdown) > 0
        assert isinstance(breakdown[0]["weight"], float)

    def test_no_match(self, engine):
        matches = [
            SearchResult(id="1", title="A", tags=["Physics"], similarity=0.5),
        ]
        sim, matched, breakdown, vec_sim = engine.calculate_tag_similarity(["AI"], matches)
        assert matched == []
        assert isinstance(sim, float)


class TestCalculateConfidence:
    def test_empty_title_and_description(self, engine):
        assert engine.calculate_confidence("", "", []) == 0.0

    def test_empty_matches(self, engine):
        conf = engine.calculate_confidence("Test", "Description", [])
        assert isinstance(conf, float)
        assert 0 <= conf <= 1

    def test_populated_inputs(self, engine):
        matches = [
            SearchResult(id="1", title="A", tags=[], similarity=0.8),
            SearchResult(id="2", title="B", tags=[], similarity=0.4),
        ]
        conf = engine.calculate_confidence("Test Title", "A description " * 50, matches, input_tags=[], matched_tag_details=[])
        assert 0 <= conf <= 1

    def test_with_tag_coverage(self, engine):
        matches = [
            SearchResult(id="1", title="A", tags=[], similarity=0.8),
            SearchResult(id="2", title="B", tags=[], similarity=0.4),
        ]
        conf = engine.calculate_confidence(
            "Test Title", "A description " * 50, matches,
            input_tags=["AI", "ML", "NLP"],
            matched_tag_details=[{"generated_keyword": "AI"}, {"generated_keyword": "ML"}],
        )
        assert 0 <= conf <= 1
        assert conf > 0


class TestGenerateKeywords:
    def test_with_user_tags(self, engine):
        result = engine.generate_keywords("Title", "Desc", user_tags=["AI", "ML"])
        assert result == ["AI", "ML"]

    def test_without_generator_uses_simple_keywords(self, engine):
        result = engine.generate_keywords("Machine Learning", "Deep neural networks")
        assert isinstance(result, list)
        assert len(result) > 0
        assert "machine" in result
