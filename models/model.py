from pydantic import BaseModel


class ChatRequest(BaseModel):
    input: str
    title: str | None = None
    tags: list[str] | None = None
    score_or_result: str | None = None
    matches_or_popularity: str | None = None
    history: str | None = None


class ChatResponse(BaseModel):
    response: str


class PingResponse(BaseModel):
    status: str


class NoveltyRequest(BaseModel):
    title: str
    description: str
    tags: list[str] | None = None


class KeywordBreakdown(BaseModel):
    keyword: str
    category: str
    weight: float
    tag_frequency_popularity: float = 0.0
    match_quality: float = 0.0
    match_count: int = 0
    specificity_score: float = 1.0
    fuzzy_score: float = 0.0
    vector_score: float = 0.0
    combined_similarity: float = 0.0
    matched_tag: str | None = None
    matched_tag_similarity: float = 0.0
    novelty: float = 0.0
    similarity: float = 0.0


class ClosestMatch(BaseModel):
    id: str
    title: str
    tags: list[str] = []
    similarity: float


class GroupedMatch(BaseModel):
    title: str
    tags: list[str] = []
    similarity: float
    duplicate_count: int = 1


class MatchedTag(BaseModel):
    generated_keyword: str
    matched_tag: str | None = None
    similarity: float = 0.0


class DimensionScores(BaseModel):
    technical_originality: int
    problem_solution_fit: int
    user_operational_impact: int
    scalability_future_proofing: int


class NoveltyResponse(BaseModel):
    novelty_score: float
    level: str
    dimension_scores: DimensionScores | None = None
    confidence: float
    semantic_similarity: float
    semantic_novelty: float
    tag_similarity: float
    tag_vector_similarity: float = 0.0
    tag_novelty: float
    closest_matches: list[ClosestMatch]
    grouped_matches: list[GroupedMatch] = []
    matched_tags: list[MatchedTag] = []
    matched_tags_simple: list[str] = []
    generated_keywords: list[str]
    keyword_breakdown: list[KeywordBreakdown] = []
    average_keyword_weight: float = 1.0
    recommendations: list[str] = []
    suggested_titles: list[str] = []
    why_score_is_low: list[str] = []
    explanation: str


class IngestPDFResponse(BaseModel):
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
    id: str
    title: str
    keywords: list[str]
    similarity: float
    keyword_overlap: float


class ProjectSearchResponse(BaseModel):
    success: bool
    input_title: str
    input_keywords: list[str]
    novelty_score: float
    risk_level: str
    closest_matches: list[ProjectSearchResult]
    recommendation: str
