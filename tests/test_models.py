import pytest
from pydantic import ValidationError

from models.model import (
    ChatRequest,
    ChatResponse,
    PingResponse,
    NoveltyRequest,
    ClosestMatch,
    NoveltyResponse,
    IngestPDFResponse,
    ProjectSearchResult,
    ProjectSearchResponse,
)


class TestChatRequest:
    def test_valid(self):
        req = ChatRequest(input="hello")
        assert req.input == "hello"
        assert req.title is None

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            ChatRequest()


class TestChatResponse:
    def test_valid(self):
        resp = ChatResponse(response="hello")
        assert resp.response == "hello"

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            ChatResponse()


class TestPingResponse:
    def test_valid(self):
        resp = PingResponse(status="ok")
        assert resp.status == "ok"

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            PingResponse()


class TestNoveltyRequest:
    def test_valid(self):
        req = NoveltyRequest(title="Test", description="Desc")
        assert req.title == "Test"
        assert req.description == "Desc"

    def test_missing_title(self):
        with pytest.raises(ValidationError):
            NoveltyRequest(description="Desc")

    def test_missing_description(self):
        with pytest.raises(ValidationError):
            NoveltyRequest(title="Test")


class TestClosestMatch:
    def test_valid(self):
        m = ClosestMatch(id="1", title="Test", similarity=0.9)
        assert m.id == "1"
        assert m.similarity == 0.9

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            ClosestMatch(id="1", title="Test")


class TestNoveltyResponse:
    def test_valid(self):
        resp = NoveltyResponse(
            novelty_score=75.0,
            level="High novelty",
            confidence=0.8,
            semantic_similarity=0.2,
            semantic_novelty=0.8,
            tag_similarity=0.3,
            tag_novelty=0.7,
            closest_matches=[],
            matched_tags=[],
            generated_keywords=[],
            explanation="Novel project",
        )
        assert resp.novelty_score == 75.0

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            NoveltyResponse(novelty_score=75.0)


class TestIngestPDFResponse:
    def test_valid(self):
        resp = IngestPDFResponse(
            success=True,
            source_file="test.pdf",
            file_hash="abc",
            total_records_found=5,
            uploaded=3,
            skipped_duplicates=2,
            failed=0,
            errors=[],
            message="Done",
        )
        assert resp.success is True
        assert resp.uploaded == 3

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            IngestPDFResponse(success=True)


class TestProjectSearchResult:
    def test_valid(self):
        r = ProjectSearchResult(
            id="1", title="Test", keywords=["AI"], similarity=0.9, keyword_overlap=0.5
        )
        assert r.id == "1"

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            ProjectSearchResult(id="1", title="Test", keywords=["AI"])


class TestProjectSearchResponse:
    def test_valid(self):
        resp = ProjectSearchResponse(
            success=True,
            input_title="Test",
            input_keywords=["AI"],
            novelty_score=75.0,
            risk_level="Medium",
            closest_matches=[],
            recommendation="Proceed",
        )
        assert resp.success is True

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            ProjectSearchResponse(success=True)
