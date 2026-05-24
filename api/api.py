import logging
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from controllers.novelty_engine import NoveltyEngine, ProjectRecord
from controllers.project_ingestion import (
    TABLE_NAME,
    ingest_project_pdf,
    get_existing_title_hashes,
)
from models.database import Database
from models.llm import Chat
from models.model import (
    ChatRequest,
    ChatResponse,
    ClosestMatch,
    DimensionScores,
    GroupedMatch,
    IngestPDFResponse,
    KeywordBreakdown,
    MatchedTag,
    NoveltyRequest,
    NoveltyResponse,
    PingResponse,
    ProjectSearchResponse,
    ProjectSearchResult,
)
from utils.cache_utils import get_cache
from utils.embedding_utils import embed_text, get_embedding_function
from utils.hash_utils import hash_text
from utils.keyword_utils import normalize_keywords, normalize_title
from utils.vectoriser import Vectoriser

logger = logging.getLogger(__name__)

router = APIRouter()
vectoriser = Vectoriser()
database = Database()
embed_fn = vectoriser.embed
llm_chat = Chat()
novelty_engine = NoveltyEngine(
    projects=[],
    embedding_function=embed_fn,
    keyword_generator=llm_chat.keywordGenertor,
    title_suggestion_generator=llm_chat.titleSuggestionGenerator,
    database=database,
    zeta=0.75,
    beta=0.25,
    top_k=5,
)


@router.get("/ping", response_model=PingResponse)
async def ping():
    """Health check endpoint.

    Returns:
        PingResponse with status "ok" if the service is running.
    """
    try:
        return PingResponse(status="ok")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/references")
async def references():
    """Placeholder references endpoint.

    Returns:
        A dict indicating the endpoint is not yet implemented.
    """
    try:
        return {"message": "not ready"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Handle a chat request, forwarding it to the LLM.
)
    Args:
        req: The ChatRequest containing the user's input and optional context.
)
    Returns:
        ChatResponse with the LLM-generated reply.
    """
    try:
        response = llm_chat.chat(
            title=req.title or "",
            tags=req.tags or [],
            score_or_result=req.score_or_result or "",
            matches_or_popularity=req.matches_or_popularity or "",
            latest_user_goal=req.input or "",
            history=req.history or ""
        )
        return ChatResponse(response=response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/novelty", response_model=NoveltyResponse)
async def evaluate_novelty(req: NoveltyRequest):
    """Evaluate the novelty of a project against the knowledge base.

    Args:
        req: The NoveltyRequest with title, description, and optional department/tags.

    Returns:
        NoveltyResponse containing scores, matched projects, and explanation.
    """
    try:
        result = novelty_engine.evaluate(
            title=req.title,
            description=req.description,
        )
        return NoveltyResponse(
            novelty_score=result["novelty_score"],
            level=result["level"],
            dimension_scores=DimensionScores(**result.get("dimension_scores", {})),
            confidence=result["confidence"],
            semantic_similarity=result["semantic_similarity"],
            semantic_novelty=result["semantic_novelty"],
            tag_similarity=result["tag_similarity"],
            tag_vector_similarity=result.get("tag_vector_similarity", 0.0),
            tag_novelty=result["tag_novelty"],
            closest_matches=[
                ClosestMatch(**m) for m in result["closest_matches"]
            ],
            grouped_matches=[
                GroupedMatch(**g) for g in result.get("grouped_matches", [])
            ],
            matched_tags=[
                MatchedTag(**mt) for mt in result.get("matched_tags", [])
            ],
            matched_tags_simple=result.get("matched_tags_simple", []),
            generated_keywords=result["generated_keywords"],
            keyword_breakdown=[
                KeywordBreakdown(**kb) for kb in result.get("keyword_breakdown", [])
            ],
            average_keyword_weight=result.get("average_keyword_weight", 1.0),
            recommendations=result.get("recommendations", []),
            suggested_titles=result.get("suggested_titles", []),
            why_score_is_low=result.get("why_score_is_low", []),
            explanation=result["explanation"],
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/novelty/ingest-pdf", response_model=IngestPDFResponse)
async def ingest_pdf_endpoint(
    file: UploadFile,
    force_reprocess: bool = False,
):
    """Upload a PDF, parse its project entries, and ingest them into the database.

    Args:
        file: The uploaded PDF file.
        force_reprocess: If True, re-ingest even if previously processed.

    Returns:
        IngestPDFResponse with ingestion statistics.
    """
    
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    if file.content_type and file.content_type not in (
        "application/pdf",
        "application/octet-stream",
    ):
        logger.warning("Unexpected content type for PDF upload: %s", file.content_type)

    content = await file.read()

    tmp_path: str | None = None
    try:
        suffix = Path(file.filename).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        result = ingest_project_pdf(
            pdf_path=tmp_path,
            force=force_reprocess,
            database=database,
            embed_fn=embed_fn,
            table_name=TABLE_NAME,
        )
        return IngestPDFResponse(**result)
    except Exception as e:
        logger.exception("PDF ingestion failed")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if tmp_path:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                pass


@router.get("/novelty/search", response_model=ProjectSearchResponse)
async def search_novelty(
    title: str,
    keywords: str = "",
    top_k: int = 5,
):
    """Search for similar projects in the database and compute a novelty score.

    Args:
        title: The project title to search for.
        keywords: Optional comma-separated keywords.
        top_k: Number of top matches to return.

    Returns:
        ProjectSearchResponse with matches, novelty score, and recommendation.
    """
    if not title or not title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    if top_k < 1 or top_k > 50:
        raise HTTPException(status_code=400, detail="top_k must be between 1 and 50")

    try:
        kw_list = normalize_keywords(keywords) if keywords else normalize_keywords(title)
        norm_title = normalize_title(title)

        combined_text = f"Title: {title}\nKeywords: {', '.join(kw_list)}"
        embedding = embed_text(combined_text, embed_fn)

        raw_matches = database.vector_search(
            TABLE_NAME,
            embedding,
            match_threshold=0.0,
            match_count=top_k,
        )

        closest: list[ProjectSearchResult] = []
        for m in raw_matches:
            db_keywords = m.get("keywords") or []
            db_kw_lower = {kw.lower() for kw in db_keywords}
            input_kw_lower = {kw.lower() for kw in kw_list}
            overlap_count = len(input_kw_lower & db_kw_lower)
            keyword_overlap = overlap_count / max(len(input_kw_lower), 1)

            closest.append(ProjectSearchResult(
                id=str(m.get("id", "")),
                title=m.get("title", ""),
                keywords=db_keywords,
                similarity=round(m.get("similarity", 0.0), 4),
                keyword_overlap=round(keyword_overlap, 4),
            ))

        if not closest:
            return ProjectSearchResponse(
                success=True,
                input_title=title,
                input_keywords=kw_list,
                novelty_score=100.0,
                risk_level="high novelty",
                closest_matches=[],
                recommendation="No similar projects found. Your project appears to be highly novel.",
            )

        max_sim = max(c.similarity for c in closest)
        avg_sim = sum(c.similarity for c in closest) / len(closest)
        avg_keyword_overlap = sum(c.keyword_overlap for c in closest) / len(closest)

        vector_score = 0.75 * max_sim + 0.25 * avg_sim
        final_similarity = 0.75 * vector_score + 0.25 * avg_keyword_overlap
        novelty_score = round((1.0 - final_similarity) * 100, 2)

        if novelty_score >= 70:
            risk_level = "high novelty"
            recommendation = "The project shows high novelty. Proceed with confidence."
        elif novelty_score >= 40:
            risk_level = "moderate novelty"
            recommendation = (
                "The project has moderate similarity to existing records. "
                "Consider narrowing the method, target users, or technical approach."
            )
        else:
            risk_level = "low novelty"
            recommendation = (
                "The project has strong overlap with existing records. "
                "Consider differentiating the scope, technology, or application domain."
            )

        return ProjectSearchResponse(
            success=True,
            input_title=title,
            input_keywords=kw_list,
            novelty_score=novelty_score,
            risk_level=risk_level,
            closest_matches=closest[:top_k],
            recommendation=recommendation,
        )
    except Exception as e:
        logger.exception("Novelty search failed")
        raise HTTPException(status_code=500, detail=str(e))
