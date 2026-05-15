from pydantic import BaseModel


class ChatRequest(BaseModel):
    """Request model for the chat endpoint."""

    input: str
    title: str | None = None
    tags: list[str] | None = None
    score_or_result: str | None = None
    matches_or_popularity: str | None = None


class ChatResponse(BaseModel):
    """Response model for the chat endpoint."""

    response: str


class PingResponse(BaseModel):
    """Response model for the ping health check endpoint."""

    status: str


class NoveltyRequest(BaseModel):
    """Request model for the novelty evaluation endpoint."""

    title: str
    description: str
    department: str | None = None
    tags: list[str] | None = None


class ClosestMatch(BaseModel):
    """A matched project record returned alongside a novelty evaluation."""

    id: str
    title: str
    department: str | None = None
    tags: list[str] = []
    similarity: float


class NoveltyResponse(BaseModel):
    """Response model for the novelty evaluation endpoint."""

    novelty_score: float
    level: str
    confidence: float
    semantic_similarity: float
    semantic_novelty: float
    tag_similarity: float
    tag_novelty: float
    closest_matches: list[ClosestMatch]
    matched_tags: list[str]
    generated_keywords: list[str]
    explanation: str


class IngestPDFResponse(BaseModel):
    """Response model for the PDF ingestion endpoint."""

    success: bool
    source_file: str
    file_hash: str
    total_records_found: int
    uploaded: int
    skipped_duplicates: int
    failed: int
    errors: list[str]
    message: str


class ProjectSearchResult(BaseModel):
    """A single project result returned from a novelty search."""

    id: str
    title: str
    keywords: list[str]
    department: str | None = None
    similarity: float
    keyword_overlap: float


class ProjectSearchResponse(BaseModel):
    """Response model for the novelty search endpoint."""

    success: bool
    input_title: str
    input_keywords: list[str]
    novelty_score: float
    risk_level: str
    closest_matches: list[ProjectSearchResult]
    recommendation: str
