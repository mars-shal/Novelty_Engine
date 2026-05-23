# Litmus Code Reference

## `main.py` — Application Entry Point

### `main()`

```python
def main() -> None:
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
```

Starts the Uvicorn server, binding to the `$PORT` environment variable (defaults to 8000). Called when running `python main.py` directly. On Render, the start command calls `uvicorn main:app` directly instead.

---

## `api/api.py` — Route Handlers

### `ping()`

```python
@router.get("/ping", response_model=PingResponse)
async def ping():
    return PingResponse(status="ok")
```

Health check. Returns `{"status": "ok"}` if the service is running.

---

### `references()`

```python
@router.get("/references")
async def references():
    return {"message": "not ready"}
```

Placeholder endpoint for future reference data.

---

### `chat()`

```python
@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    response = llm_chat.chat(
        title=req.title or "",
        tags=req.tags or [],
        score_or_result=req.score_or_result or "",
        matches_or_popularity=req.matches_or_popularity or "",
        latest_user_goal=req.input or "",
    )
    return ChatResponse(response=response)
```

Forwards a user query to the Litmus Guide (Groq LLM). Passes project context (title, tags, score, matches) so the assistant can give informed advice.

---

### `evaluate_novelty()`

```python
@router.post("/novelty", response_model=NoveltyResponse)
async def evaluate_novelty(req: NoveltyRequest):
    result = novelty_engine.evaluate(
        title=req.title,
        description=req.description,
        department=req.department,
    )
    return NoveltyResponse(
        novelty_score=result["novelty_score"],
        level=result["level"],
        confidence=result["confidence"],
        semantic_similarity=result["semantic_similarity"],
        semantic_novelty=result["semantic_novelty"],
        tag_similarity=result["tag_similarity"],
        tag_novelty=result["tag_novelty"],
        closest_matches=[ClosestMatch(**m) for m in result["closest_matches"]],
        matched_tags=result["matched_tags"],
        generated_keywords=result["generated_keywords"],
        explanation=result["explanation"],
    )
```

Full novelty evaluation. Calls `NoveltyEngine.evaluate()` and maps the result dict to the `NoveltyResponse` pydantic model.

---

### `ingest_pdf_endpoint()`

```python
@router.post("/novelty/ingest-pdf", response_model=IngestPDFResponse)
async def ingest_pdf_endpoint(
    file: UploadFile,
    department: str | None = None,
    force_reprocess: bool = False,
):
```

Accepts a PDF upload, saves to a temp file, calls `ingest_project_pdf()`, returns ingestion statistics. Cleans up the temp file in a `finally` block. Only accepts `.pdf` files.

---

### `search_novelty()`

```python
@router.get("/novelty/search", response_model=ProjectSearchResponse)
async def search_novelty(
    title: str,
    keywords: str = "",
    department: str | None = None,
    top_k: int = 5,
):
```

Lightweight novelty lookup by title and keywords. Embeds the title + keywords, runs a vector search against the knowledge base, computes a weighted novelty score (75% vector similarity + 25% keyword overlap), and returns a risk level with recommendation.

---

## `controllers/novelty_engine.py` — Core Novelty Logic

### `ProjectRecord`

```python
@dataclass
class ProjectRecord:
    id: str
    title: str
    description: str
    department: str | None
    tags: list[str]
    embedding: list[float]
```

Dataclass representing a project loaded from the knowledge base, including its pre-computed embedding vector.

---

### `SearchResult`

```python
@dataclass
class SearchResult:
    id: str
    title: str
    department: str | None
    tags: list[str]
    similarity: float
```

Dataclass for a vector search match, carrying the similarity score.

---

### `NoveltyEngine.__init__()`

```python
def __init__(
    self,
    projects: list[ProjectRecord] | None = None,
    embedding_function: Callable[[str], list[float]] | None = None,
    keyword_generator: Callable[[str, str], list[str]] | None = None,
    database: Database | None = None,
    zeta: float = 0.75,
    beta: float = 0.25,
    top_k: int = 5,
    department_boost: float = 0.05,
):
```

Initialises the engine with configurable weights (`zeta` for semantic novelty, `beta` for tag novelty), an embedding function, a keyword generator, and a database connection. Automatically normalises weights to sum to 1.0.

---

### `NoveltyEngine.load_projects_from_db()`

```python
def load_projects_from_db(self) -> list[ProjectRecord]:
    rows = self._database.select("project_knowledge_base")
    records = [ProjectRecord(...) for r in rows]
    self._projects = records
    return records
```

Fetches all project records from the Supabase `project_knowledge_base` table and converts them to `ProjectRecord` objects in memory.

---

### `NoveltyEngine.generate_keywords()`

```python
def generate_keywords(
    self,
    title: str,
    description: str,
    user_tags: list[str] | None = None,
) -> list[str]:
    if user_tags:
        return user_tags
    if self._keyword_generator:
        return self._keyword_generator(title, description)
    return self._simple_keywords(title, description)
```

Returns user-supplied tags if provided, otherwise delegates to the LLM keyword generator, falling back to simple extraction.

---

### `NoveltyEngine._simple_keywords()`

```python
@staticmethod
def _simple_keywords(title: str, description: str) -> list[str]:
    text = f"{title} {description}".lower()
    words = re.split(r"[^a-zA-Z0-9-]+", text)
    filtered = [w for w in words if len(w) > 2 and w not in STOP_WORDS]
    # deduplicate preserving order
    return unique[:10]
```

Fallback keyword extraction: splits text on non-alphanumeric characters, filters out stop words and short tokens, returns up to 10 unique keywords.

---

### `NoveltyEngine.build_project_text()`

```python
@staticmethod
def build_project_text(title, description, department=None, tags=None) -> str:
    parts = [title, description]
    if department:
        parts.append(f"Department: {department}")
    if tags:
        parts.append(f"Keywords: {', '.join(tags)}")
    return ". ".join(parts)
```

Joins title, description, department, and keywords into a single string for embedding.

---

### `NoveltyEngine.cosine_similarity()`

```python
@staticmethod
def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(ax * bx for ax, bx in zip(a, b))
    norm_a = math.sqrt(sum(ax * ax for ax in a))
    norm_b = math.sqrt(sum(bx * bx for bx in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
```

Pure-Python cosine similarity between two vectors. Raises `ValueError` on dimension mismatch. Returns 0.0 for zero vectors.

---

### `NoveltyEngine.vector_search()`

```python
def vector_search(
    self,
    embedding: list[float],
    department: str | None = None,
) -> list[SearchResult]:
```

Searches in-memory projects by cosine similarity. Optionally boosts scores for same-department matches by `department_boost`. Returns top-k results sorted descending.

---

### `NoveltyEngine.calculate_semantic_novelty()`

```python
def calculate_semantic_novelty(
    self, matches: list[SearchResult]
) -> tuple[float, float]:
    scores = [m.similarity for m in matches]
    semantic_similarity = 0.65 * max(scores) + 0.35 * avg(scores)
    semantic_novelty = 1.0 - semantic_similarity
    return semantic_similarity, semantic_novelty
```

Computes semantic similarity as a weighted blend of the max and average match scores. Novelty is the inverse.

---

### `NoveltyEngine.calculate_tag_similarity()`

```python
def calculate_tag_similarity(
    self, input_tags: list[str], matches: list[SearchResult]
) -> tuple[float, list[str]]:
```

Compares each input tag against all database tags using fuzzy matching:
- Exact match → 1.0
- Substring match → 0.7
- Character overlap → up to 0.5

Returns the average tag similarity and the list of matched tag strings.

---

### `NoveltyEngine.calculate_confidence()`

```python
def calculate_confidence(self, title, description, matches) -> float:
```

Blends four factors into a confidence score (0–1):
- Description length (caps at 300 chars)
- Database size (caps at 50 projects)
- Match count relative to `top_k`
- Score spread among matches (signal strength)

---

### `NoveltyEngine._get_novelty_level()`

```python
@staticmethod
def _get_novelty_level(score: float) -> str:
    if score <= 20: return "Very low novelty"
    if score <= 40: return "Low novelty"
    if score <= 60: return "Moderate novelty"
    if score <= 80: return "High novelty"
    return "Very high novelty"
```

Maps a numeric score (0–100) to a categorical level.

---

### `NoveltyEngine.evaluate()`

```python
def evaluate(self, title, description, department=None, tags=None) -> dict:
```

Main evaluation pipeline:
1. Validate inputs (title and description required)
2. Generate keywords (user tags or LLM or simple extraction)
3. Build project text and embed it
4. Vector search against Supabase or in-memory projects
5. Compute semantic similarity/novelty
6. Compute tag similarity/novelty
7. Weighted final score = 100 × (ζ × semantic_novelty + β × tag_novelty)
8. Compute confidence
9. Build explanation string
10. Return full result dict

---

## `controllers/project_ingestion.py` — PDF Ingestion

### `get_existing_title_hashes()`

```python
def get_existing_title_hashes(database, table_name) -> set[str]:
```

Fetches all `title_hash` values from the database table, with caching via `Cache`. Invalidates when new records are inserted.

---

### `invalidate_hashes_cache()`

```python
def invalidate_hashes_cache(table_name: str):
    get_cache().set(f"existing_hashes:{table_name}", None)
    get_cache().save()
```

Clears the cached title hashes so subsequent calls re-fetch from the database.

---

### `ingest_project_pdf()`

```python
def ingest_project_pdf(
    pdf_path: str,
    department=None, force=False,
    database=None, embed_fn=None, table_name=None,
) -> dict:
```

Full ingestion pipeline:
1. Hash the file; skip if already ingested (unless `force=True`)
2. Extract text via `pdfplumber`
3. Parse records using `parse_project_records()`
4. Embed each record (title, keyword, combined vectors)
5. Deduplicate against existing title hashes
6. Batch upload to Supabase; fall back to individual inserts on failure
7. Invalidate hash cache and persist file-level cache

---

### `_batch_upload()`

```python
def _batch_upload(database, table_name, records):
```

Inserts all records in a single Supabase API call.

---

### `_individual_upload()`

```python
def _individual_upload(database, table_name, records, errors) -> int:
```

Inserts records one at a time, collecting per-record error messages. Returns the failure count.

---

## `models/model.py` — Pydantic Schemas

### `ChatRequest`

```python
class ChatRequest(BaseModel):
    input: str
    title: str | None = None
    tags: list[str] | None = None
    score_or_result: str | None = None
    matches_or_popularity: str | None = None
```

### `ChatResponse`

```python
class ChatResponse(BaseModel):
    response: str
```

### `PingResponse`

```python
class PingResponse(BaseModel):
    status: str
```

### `NoveltyRequest`

```python
class NoveltyRequest(BaseModel):
    title: str
    description: str
    department: str | None = None
    tags: list[str] | None = None
```

### `ClosestMatch`

```python
class ClosestMatch(BaseModel):
    id: str
    title: str
    department: str | None = None
    tags: list[str] = []
    similarity: float
```

### `NoveltyResponse`

```python
class NoveltyResponse(BaseModel):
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
```

### `IngestPDFResponse`

```python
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
```

### `ProjectSearchResult`

```python
class ProjectSearchResult(BaseModel):
    id: str
    title: str
    keywords: list[str]
    department: str | None = None
    similarity: float
    keyword_overlap: float
```

### `ProjectSearchResponse`

```python
class ProjectSearchResponse(BaseModel):
    success: bool
    input_title: str
    input_keywords: list[str]
    novelty_score: float
    risk_level: str
    closest_matches: list[ProjectSearchResult]
    recommendation: str
```

---

## `models/database.py` — Supabase Client Wrapper

### `Database.__init__()`

```python
def __init__(self):
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    self.client = create_client(url, key) if url and key else None
```

Creates a Supabase client only if credentials are present in the environment.

---

### `Database._require_client()`

```python
def _require_client(self):
    if not self.client:
        raise RuntimeError("Supabase client not initialized.")
```

Guard method ensuring the client is configured before any database operation.

---

### `Database.insert(table, data)`

```python
def insert(self, table: str, data: dict | list[dict]) -> list[dict]:
    result = self.client.table(table).insert(data).execute()
    return result.data
```

Inserts one or more rows. Wraps `APIError` in `RuntimeError`.

---

### `Database.upsert(table, data, on_conflict)`

```python
def upsert(self, table, data, on_conflict=None) -> list[dict]:
    query = self.client.table(table).upsert(data)
    if on_conflict:
        query = query.on_conflict(on_conflict)
    return query.execute().data
```

Insert or update with optional conflict target column(s).

---

### `Database.select(table, columns, match)`

```python
def select(self, table, columns="*", match=None) -> list[dict]:
    query = self.client.table(table).select(columns)
    if match:
        for key, value in match.items():
            query = query.eq(key, value)
    return query.execute().data
```

Select rows with optional equality filters.

---

### `Database.update(table, match, data)`

```python
def update(self, table, match, data) -> list[dict]:
    query = self.client.table(table).update(data)
    for key, value in match.items():
        query = query.eq(key, value)
    return query.execute().data
```

Update rows matching all given equality filters.

---

### `Database.delete(table, match)`

```python
def delete(self, table, match) -> list[dict]:
    query = self.client.table(table).delete()
    for key, value in match.items():
        query = query.eq(key, value)
    return query.execute().data
```

Delete rows matching all given equality filters.

---

### `Database.vector_search(table, embedding, match_threshold, match_count)`

```python
def vector_search(self, table, embedding, match_threshold=0.7, match_count=10) -> list[dict]:
    result = self.client.rpc(
        f"match_{table}",
        {
            "query_embedding": embedding,
            "match_threshold": match_threshold,
            "match_count": match_count,
        },
    ).execute()
    return result.data
```

Calls the Postgres RPC function `match_<table>` (defined in the Supabase migration) to perform pgvector cosine similarity search.

---

### `Database.insert_project()`

```python
def insert_project(self, title, author, keywords, embedding) -> list[dict]:
    return self.insert("projects", {
        "title": title, "author": author,
        "keywords": keywords, "embedding": embedding,
    })
```

Convenience method for inserting into the legacy `projects` table.

---

### `Database.search_projects_by_keywords(keywords)`

```python
def search_projects_by_keywords(self, keywords) -> list[dict]:
    return self.select("projects", match={"keywords": keywords})
```

Exact keyword match search on the legacy `projects` table.

---

### `Database.search_projects_by_embedding(embedding, threshold, limit)`

```python
def search_projects_by_embedding(self, embedding, threshold=0.7, limit=10) -> list[dict]:
    return self.vector_search("projects", embedding, threshold, limit)
```

Vector search on the legacy `projects` table.

---

### `Database.search_knowledge_base(embedding, threshold, limit)`

```python
def search_knowledge_base(self, embedding, threshold=0.0, limit=10) -> list[dict]:
    return self.vector_search("project_knowledge_base", embedding, threshold, limit)
```

Vector search on the `project_knowledge_base` table. Uses a default threshold of 0.0 to return all matches sorted by similarity.

---

### `Database.count(table)`

```python
def count(self, table) -> int:
    result = self.client.table(table).select("*", count="exact").execute()
    return result.count or 0
```

Returns the total row count for a table using Supabase's `count=exact` parameter.

---

### `Database.raw()`

```python
def raw(self) -> Client:
    return self.client
```

Exposes the underlying Supabase client for direct access.

---

## `models/llm.py` — Groq LLM Wrapper

### `Chat.keywordGenertor(title, description)`

```python
def keywordGenertor(self, title: str, description: str = "") -> list:
    prompt = f"""Extract 2-5 key technical keywords from the following project title.
    Return ONLY the keywords separated by spaces, with each word capitalized.
    ...
    Title: "{title}"
    Keywords:"""
    chat_completion = client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model="llama-3.3-70b-versatile",
    )
    return chat_completion.choices[0].message.content.strip().split()
```

Prompts the LLM to extract 2-5 capitalized keywords from a project title. Splits the response on whitespace and returns as a list.

---

### `Chat.chat(title, tags, score_or_result, matches_or_popularity, latest_user_goal)`

```python
def chat(self, title, tags, score_or_result, matches_or_popularity, latest_user_goal) -> str:
    prompt = f"""Context:
    Topic/title: {title}
    Tags/keywords: {tags}
    Novelty score/result: {score_or_result}
    Matches/popularity info: {matches_or_popularity}
    User goal: {latest_user_goal}"""
    # system prompt instructs the model to act as "Litmus Guide"
    chat_completion = client.chat.completions.create(
        messages=[{"role": "system", "content": "You are Litmus Guide..."}, {"role": "user", "content": prompt}],
        model="llama-3.3-70b-versatile",
    )
    return chat_completion.choices[0].message.content or ""
```

Sends a conversational prompt with project context to the LLM. The system prompt instructs the model to act as a concise novelty-evaluation assistant that never invents data.

---

## `utils/algorithm.py` — Scoring Functions

### `Algorithm.popularity(matched_tags, nth_tags)`

```python
def popularity(self, matched_tags, nth_tags) -> float:
    try:
        return matched_tags / nth_tags
    except ZeroDivisionError:
        return 0.0
```

Ratio of matched tags to total tags.

---

### `Algorithm.tagScore(n_tags, n_matches, nth_popularity)`

```python
def tagScore(self, n_tags, n_matches, nth_popularity) -> float:
    alpha = nth_popularity / n_tags
    epsilon = math.log2(alpha)
    return epsilon / n_matches
```

Log-based tag novelty score: `log2(popularity / n_tags) / n_matches`.

---

### `Algorithm.averageTagScore(set_n_tag, set_n_matches, set_nth_popularity)`

```python
def averageTagScore(self, set_n_tag, set_n_matches, set_nth_popularity) -> float:
    scores = [self.tagScore(n, m, p) for (_, n), (_, m), (_, p) in zip(...)]
    return sum(scores) / len(scores) if scores else 0.0
```

Averages `tagScore` across multiple tag sets.

---

### `Algorithm.similarityNovelty(similarity)`

```python
def similarityNovelty(self, similarity) -> float:
    if similarity == 0:
        return float("inf")
    return 1 / similarity
```

Inverse of similarity. Returns infinity for zero similarity.

---

### `Algorithm.noveltyScore(*scores)`

```python
def noveltyScore(self, *scores) -> float:
    if not scores:
        return 0.0
    return round(sum(scores) / len(scores), 2)
```

Rounded average of one or more novelty scores.

---

## `utils/vectoriser.py` — ONNX Embedding Model

### `_ensure_model_files()`

```python
def _ensure_model_files() -> pathlib.Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        dest = CACHE_DIR / name
        if not dest.exists():
            url = f"{HF_BASE}/{MODEL_REPO}/resolve/main/{name}"
            urllib.request.urlretrieve(url, dest)
    return CACHE_DIR
```

Downloads the ONNX model, tokenizer, and config from HuggingFace to `/tmp/embedding_model/` on first use. Files are cached for subsequent runs.

---

### `Vectoriser.__init__()`

```python
def __init__(self):
    model_dir = _ensure_model_files()
    self._session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
    self._tokenizer = Tokenizer.from_file(tokenizer_path)
    self._tokenizer.enable_padding(pad_id=0, length=512)
    self._tokenizer.enable_truncation(max_length=512)
```

Initialises the ONNX runtime session (CPU only) and the HuggingFace tokenizer with padding and truncation at 512 tokens.

---

### `Vectoriser._mean_pool(hidden, attention_mask)`

```python
def _mean_pool(self, hidden, attention_mask):
    mask = attention_mask.astype(np.float32)[:, :, np.newaxis]
    return (hidden * mask).sum(axis=1) / mask.sum(axis=1).clip(min=1e-9)
```

Averages token embeddings weighted by the attention mask, ignoring padding tokens.

---

### `Vectoriser._normalize(vec)`

```python
def _normalize(self, vec):
    norm = np.linalg.norm(vec, axis=1, keepdims=True)
    return vec / norm.clip(min=1e-9)
```

L2-normalises the embedding vector so cosine similarity becomes a simple dot product.

---

### `Vectoriser._encode(text)`

```python
def _encode(self, text: str | list[str]) -> list[float] | list[list[float]]:
```

Core encoding pipeline: tokenises, runs the ONNX model, mean-pools, normalises, and returns the embedding. Accepts a single string or a batch.

---

### `Vectoriser.embed(text)`

```python
def embed(self, text: str) -> list[float]:
    return self._encode(text)
```

Public method: embeds a single text string. Returns a 384-dimensional float vector.

---

### `Vectoriser.embed_batch(texts)`

```python
def embed_batch(self, texts: list[str]) -> list[list[float]]:
    return self._encode(texts)
```

Public method: embeds a batch of text strings.

---

## `utils/embedding_utils.py` — Embedding Helpers

### `get_embedding_function()`

```python
def get_embedding_function() -> Callable[[str], list[float]]:
    return Vectoriser().embed
```

Factory function that returns a ready-to-use embedding callable.

---

### `embed_text(text, embed_fn)`

```python
def embed_text(text, embed_fn=None) -> list[float]:
    text_hash = hash_text(text)
    cache_key = f"embed:{text_hash}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    embedding = embed_fn(text)
    cache.set(cache_key, embedding)
    return embedding
```

Generates an embedding with LRU caching by text hash. Avoids re-embedding identical text.

---

### `embed_project_record(record, embed_fn)`

```python
def embed_project_record(record, embed_fn=None) -> dict:
```

Generates three embeddings for a project record:
- `title_embedding` — from the title alone
- `keyword_embedding` — from the keywords (or title fallback)
- `combined_embedding` — from `"Title: ...\nKeywords: ..."`

Augments and returns the record dict.

---

### `embed_batch(records, embed_fn)`

```python
def embed_batch(records, embed_fn=None) -> list[dict]:
    return [embed_project_record(r, embed_fn) for r in records]
```

Maps `embed_project_record` over a list of records.

---

## `utils/keyword_utils.py` — Keyword & Title Normalisation

### `normalize_title(title)`

```python
def normalize_title(title: str) -> str:
    normalized = title.strip().lower()
    normalized = " ".join(normalized.split())
    normalized = normalized.rstrip(".,;:!?-'\"")
    return normalized
```

Lowercases, collapses whitespace, and strips trailing punctuation from a title.

---

### `normalize_keywords(raw_keywords)`

```python
def normalize_keywords(raw_keywords: str | list[str]) -> list[str]:
    if isinstance(raw_keywords, list):
        return _normalize_keyword_list(raw_keywords)
    parts = re.split(r"\s*[,;|/]\s*", raw_keywords.strip())
    return _normalize_keyword_list(parts)
```

Accepts a delimited string (comma, semicolon, pipe, slash) or a list. Returns deduplicated, lowercased, stripped keywords.

---

### `_normalize_keyword_list(keywords)`

```python
def _normalize_keyword_list(keywords: list[str]) -> list[str]:
    seen = set()
    result = []
    for kw in keywords:
        kw = kw.strip().strip(".,;:!?'\"").strip()
        if not kw:
            continue
        lower = kw.lower()
        if lower not in seen and len(lower) > 1:
            seen.add(lower)
            result.append(lower)
    return result
```

Deduplicates and normalises a keyword list. Filters out single-character keywords.

---

### `build_embedding_text(title, keywords)`

```python
def build_embedding_text(title: str, keywords: list[str]) -> str:
    kw_str = ", ".join(keywords) if keywords else ""
    if kw_str:
        return f"Title: {title}\nKeywords: {kw_str}"
    return title
```

Formats a title and keyword list into the standard embedding input format.

---

## `utils/hash_utils.py` — Hashing Utilities

### `hash_file(file_path, algorithm)`

```python
def hash_file(file_path: str, algorithm: str = "sha256") -> str:
    h = hashlib.new(algorithm)
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()
```

Streaming hash of a file's contents (default SHA-256).

---

### `hash_text(text, algorithm)`

```python
def hash_text(text: str, algorithm: str = "sha256") -> str:
    return hashlib.new(algorithm, text.encode("utf-8")).hexdigest()
```

Hash of a text string (default SHA-256).

---

### `hash_title(title)`

```python
def hash_title(title: str) -> str:
    normalized = title.strip().lower()
    normalized = " ".join(normalized.split())
    normalized = normalized.rstrip(".,;:!?")
    return hash_text(normalized)
```

Normalises a title (lowercase, collapse spaces, strip punctuation) then hashes it. Used for deduplication in the knowledge base.

---

## `utils/cache_utils.py` — Thread-Safe Cache

### `Cache.__init__(persist_path)`

```python
def __init__(self, persist_path: str | None = None):
    self._memory: dict[str, Any] = {}
    self._lock = threading.Lock()
    self._persist_path = persist_path
    if persist_path:
        self._load_from_disk()
```

In-memory dict with optional JSON file persistence. Thread-safe via `threading.Lock`.

---

### `Cache.get(key)` / `Cache.set(key, value)` / `Cache.has(key)` / `Cache.clear()` / `Cache.save()`

```python
def get(self, key: str) -> Any | None:
    with self._lock:
        return self._memory.get(key)

def set(self, key: str, value: Any):
    with self._lock:
        self._memory[key] = value
        if self._persist_path and len(self._memory) % 10 == 0:
            self._save_to_disk()

def has(self, key: str) -> bool:
    with self._lock:
        return key in self._memory

def clear(self):
    with self._lock:
        self._memory.clear()
        if self._persist_path:
            self._save_to_disk()

def save(self):
    with self._lock:
        if self._persist_path:
            self._save_to_disk()
```

Thread-safe key-value operations with automatic persistence every 10 writes.

---

### `get_cache(persist_path)`

```python
def get_cache(persist_path: str | None = None) -> Cache:
    global _global_cache
    if _global_cache is None:
        _global_cache = Cache(persist_path=persist_path)
    return _global_cache
```

Global singleton accessor for the `Cache` instance.

---

## `utils/pdf_utils.py` — PDF Text Extraction

### `extract_text_from_pdf(pdf_path)`

```python
def extract_text_from_pdf(pdf_path: str) -> str:
    import pdfplumber
    with pdfplumber.open(pdf_path) as pdf:
        pages = [page.extract_text() for page in pdf.pages if page.extract_text()]
    return "\n".join(pages)
```

Extracts text from all pages of a PDF using pdfplumber. Raises `RuntimeError` if pdfplumber is not installed or extraction fails.

---

## `utils/project_parser.py` — Project Record Parsing

### `parse_project_records(text, source_file, department)`

```python
def parse_project_records(text, source_file=None, department=None) -> list[dict]:
```

Tries multiple format parsers in order and returns results from the first that succeeds:
1. **Compact numbered** (Bells University style) — `NUMBER TITLE AUTHOR KW1, KW2, ...`
2. **Numbered list** — `1. Title` with optional `Keywords: ...` line
3. **TSV/table** — tab-separated or multi-space columns
4. **Label** — `Project Title: ...` / `Keywords: ...` blocks
5. **Pipe table** — `Title | Keywords` Markdown-style tables

---

### `_make_record(title, keywords, source_file, department)`

```python
def _make_record(title, keywords, source_file, department) -> dict:
    norm_title = normalize_title(title)
    title_hash = hash_title(raw_title)
    embedding_text = f"Title: {raw_title}\nKeywords: {', '.join(keywords)}"
    return {
        "title": raw_title, "normalized_title": norm_title,
        "title_hash": title_hash, "keywords": keywords,
        "department": department, "source_file": source_file or "",
        "raw_text": raw_title, "embedding_text": embedding_text,
    }
```

Standardises a parsed title and keywords into the record format expected by the ingestion pipeline.

---

### `_try_compact_numbered_format(text, source_file, department)`

```python
def _try_compact_numbered_format(text, source_file, department) -> list[dict]:
```

Parses Bells University style records: each entry starts with a number, followed by title, author, and comma-separated keywords on one or more lines. Uses `_split_title_keywords_from_body()` to separate title from author names and keywords.

---

### `_split_title_keywords_from_body(body)`

```python
def _split_title_keywords_from_body(body: str) -> tuple[str, list[str]]:
```

Splits a combined string like `"AI Crop Disease Detection John Doe Deep Learning, Agriculture"` into a clean title and keyword list. Uses a comprehensive set of common Nigerian names (`_get_name_set()`) to filter out author names from keywords.

---

### `_extract_title_from_mixed_text(text)`

```python
def _extract_title_from_mixed_text(text: str) -> str:
    text = text.strip()
    idx = text.find("Bells University")
    if idx > 0:
        text = text[:idx].strip()
    text = re.sub(r"\s*[,\s;]+$", "", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text
```

Cleans a title by stripping trailing "Bells University" references, trailing punctuation, and collapsing whitespace.

---

### `_get_name_set()`

```python
def _get_name_set() -> set[str]:
    return { "ogunkanmi", "olamide", ... }
```

Returns a set of ~400 common Nigerian first and last names used to distinguish author names from project keywords during parsing.

---

### `_try_numbered_format(text, source_file, department)`

```python
def _try_numbered_format(text, source_file, department) -> list[dict]:
```

Parses simple numbered lists: `1. Project Title` followed by an optional `Keywords: kw1, kw2` line.

---

### `_try_tsv_format(text, source_file, department)`

```python
def _try_tsv_format(text, source_file, department) -> list[dict]:
```

Parses tab-separated or multi-space-separated tables with title and keyword columns.

---

### `_try_label_format(text, source_file, department)`

```python
def _try_label_format(text, source_file, department) -> list[dict]:
```

Parses records with labelled fields: `Project Title: ...` / `Keywords: ...` separated by blank lines.

---

### `_try_pipe_table_format(text, source_file, department)`

```python
def _try_pipe_table_format(text, source_file, department) -> list[dict]:
```

Parses Markdown-style pipe tables: `Title | Keywords, Go, Here`. Skips header rows containing "title" and "keyword".

---

### `_is_mostly_keywords(text)`

```python
def _is_mostly_keywords(text: str) -> bool:
    parts = [p.strip() for p in text.split(",")]
    return len(parts) >= 2 and all(len(p.split()) <= 4 for p in parts)
```

Heuristic: returns `True` if the text has at least two comma-separated parts, each with at most 4 words. Used by the TSV parser to distinguish keyword columns from title columns.
