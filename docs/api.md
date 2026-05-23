# Litmus API Documentation

## Overview

Litmus evaluates the novelty of project titles and descriptions against a knowledge base of existing projects. It uses a brutally honest AI assistant to help users interpret results and improve their proposals.

- **Base URL**: `http://localhost:8000`
- **Format**: JSON for all request and response bodies (except PDF upload)
- **Server**: Uvicorn, configured in `main.py`

---

## Authentication

The current API has **no authentication**. All endpoints are publicly accessible. Add authentication headers or API keys before deploying to production.

---

## Endpoints

### `GET /ping`

Health check to verify the server is running.

**Response** — `PingResponse`

| Field   | Type   | Description       |
| ------- | ------ | ----------------- |
| `status`| string | Always `"ok"`     |

**Example:**

```http
GET /ping
```

```json
{
  "status": "ok"
}
```

**curl:**

```bash
curl http://localhost:8000/ping
```

---

### `POST /chat`

Chat with the Litmus Guide AI assistant. The assistant has context about the project's title, tags, novelty score, and matches, and can help you interpret results or improve your proposal.

**Request body** — `ChatRequest`

| Field                | Type           | Required | Description                                    |
| -------------------- | -------------- | -------- | ---------------------------------------------- |
| `input`              | string         | **Yes**  | The user's question or goal                    |
| `title`              | string or null | No       | Project title / topic                          |
| `tags`               | string[] or null | No     | Keywords or tags for the project               |
| `score_or_result`    | string or null | No       | Novelty score or evaluation result             |
| `matches_or_popularity` | string or null | No    | Info about similar matches or popularity       |

**Response** — `ChatResponse`

| Field     | Type   | Description            |
| --------- | ------ | ---------------------- |
| `response`| string | The assistant's reply  |

**Example request:**

```json
{
  "input": "How can I make my project more novel?",
  "title": "Blockchain-based voting system",
  "tags": ["blockchain", "voting", "security"],
  "score_or_result": "35.2 (low novelty)",
  "matches_or_popularity": "12 similar projects found"
}
```

**Example response:**

```json
{
  "response": "Your project scored in the low novelty range mainly because blockchain-based voting is a well-explored area. To differentiate, consider narrowing to a specific context (e.g., university elections), adding a novel verification mechanism, or targeting a unique demographic."
}
```

**curl:**

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "input": "How can I make my project more novel?",
    "title": "Blockchain-based voting system",
    "tags": ["blockchain", "voting", "security"],
    "score_or_result": "35.2 (low novelty)",
    "matches_or_popularity": "12 similar projects found"
  }'
```

---

### `POST /novelty`

Evaluate the novelty of a project title and description against the existing knowledge base. Returns a detailed novelty assessment including scores, closest matches, matched tags, and AI-generated keywords.

**Request body** — `NoveltyRequest`

| Field         | Type           | Required | Description                                     |
| ------------- | -------------- | -------- | ----------------------------------------------- |
| `title`       | string         | **Yes**  | Project title                                   |
| `description` | string         | **Yes**  | Project description                             |
| `tags`        | string[] or null | No     | Optional user-provided tags                     |

**Response** — `NoveltyResponse`

| Field                 | Type           | Description                                                |
| --------------------- | -------------- | ---------------------------------------------------------- |
| `novelty_score`       | float          | Overall novelty score (0–100)                              |
| `level`               | string         | Innovation category (see below)                            |
| `dimension_scores`    | object         | Breakdown across 4 innovation dimensions (see below)       |
| `confidence`          | float          | Confidence in the score (0–1)                              |
| `semantic_similarity` | float          | Semantic similarity to closest matches (0–1)               |
| `semantic_novelty`    | float          | 1 − `semantic_similarity` (0–1)                            |
| `tag_similarity`      | float          | Combined fuzzy + vector tag overlap with existing projects (0–1) |
| `tag_vector_similarity` | float        | Vector-based tag similarity component (0–1)                |
| `tag_novelty`         | float          | 1 − `tag_similarity` (0–1)                                 |
| `closest_matches`     | object[]       | Top similar projects from the knowledge base               |
| `matched_tags`        | object[]       | Tags that matched existing records with similarity scores  |
| `generated_keywords`  | string[]       | AI-generated keywords from the title and description       |
| `explanation`         | string         | Human-readable explanation of the score                    |

**Innovation categories (Novelty Innovation Matrix):**

| Score Range | Category       | Definition                                                              |
| ----------- | -------------- | ----------------------------------------------------------------------- |
| 0–25        | Derivative     | Re-skinning an existing product with minor UI changes                   |
| 26–50       | Incremental    | Improves efficiency by a small margin; solves a known problem           |
| 51–75       | Disruptive     | Challenges the status quo; introduces a new workflow or cost structure  |
| 76–100      | Transformative | Creates an entirely new ecosystem; solves previously unsolvable problems |

**`dimension_scores` — `DimensionScores` schema**

| Field                       | Type | Range | Description                                              |
| --------------------------- | ---- | ----- | -------------------------------------------------------- |
| `technical_originality`     | int  | 0–30  | Novelty of the technical approach                        |
| `problem_solution_fit`      | int  | 0–30  | How well the problem is addressed                        |
| `user_operational_impact`   | int  | 0–20  | Ease of use and integration                              |
| `scalability_future_proofing` | int | 0–20  | Adaptability across contexts                             |

**`closest_matches[]` — `ClosestMatch` schema**

| Field        | Type     | Description                           |
| ------------ | -------- | ------------------------------------- |
| `id`         | string   | Internal ID of the matched project    |
| `title`      | string   | Project title                         |
| `tags`       | string[] | Keywords/tags                         |
| `similarity` | float    | Semantic similarity score (0–1)       |

**Example request:**

```json
{
  "title": "AI-powered crop disease detection using drone imagery",
  "description": "This project uses convolutional neural networks on multispectral drone imagery to detect early-stage fungal infections in maize crops.",
  "tags": ["deep learning", "agriculture", "drones"]
}
```

**Example response:**

```json
{
  "novelty_score": 72.4,
  "level": "Disruptive",
  "dimension_scores": {
    "technical_originality": 22,
    "problem_solution_fit": 18,
    "user_operational_impact": 15,
    "scalability_future_proofing": 17
  },
  "confidence": 0.85,
  "semantic_similarity": 0.28,
  "semantic_novelty": 0.72,
  "tag_similarity": 0.35,
  "tag_vector_similarity": 0.28,
  "tag_novelty": 0.65,
  "closest_matches": [
    {
      "id": "proj-042",
      "title": "Plant disease classification using deep learning",
      "tags": ["deep learning", "plant disease", "classification"],
      "similarity": 0.31
    },
    {
      "id": "proj-107",
      "title": "Drone-based crop health monitoring system",
      "tags": ["drones", "crop monitoring", "remote sensing"],
      "similarity": 0.25
    }
  ],
  "matched_tags": [
    {"generated_keyword": "deep learning", "matched_tag": "deep learning", "similarity": 0.8}
  ],
  "generated_keywords": ["Deep Learning", "Plant Disease", "Drone Imaging", "Multispectral Analysis", "Maize Crop Health"],
  "explanation": "The project is classified as Disruptive with a score of 72.4/100 and falls into a technical/scientific domain. The closest match is \"Plant disease classification using deep learning\" at 31% similarity (a technical/scientific domain). The weakest dimension is Problem-Solution Fit (18/30). Target a more significant or underserved problem. To improve, narrow the scope to a specific user group, location, technical method, or sub-problem within the same domain."
}
```

**curl:**

```bash
curl -X POST http://localhost:8000/novelty \
  -H "Content-Type: application/json" \
  -d '{
    "title": "AI-powered crop disease detection using drone imagery",
    "description": "This project uses convolutional neural networks on multispectral drone imagery to detect early-stage fungal infections in maize crops.",
    "tags": ["deep learning", "agriculture", "drones"]
  }'
```

---

### `POST /novelty/ingest-pdf`

Upload a PDF to parse and ingest project records into the knowledge base. The PDF should contain structured project data that the system can extract and embed.

**Request:** `multipart/form-data`

| Field             | Type    | Required | Description                                          |
| ----------------- | ------- | -------- | ---------------------------------------------------- |
| `file`            | file    | **Yes**  | PDF file containing project records                  |
| `force_reprocess` | boolean | No       | Reprocess even if file hash matches a previous upload (default `false`) |

**Notes:**

- Only **PDF** files are accepted (returns 400 otherwise).
- The file is saved to a temporary location during processing and cleaned up afterward.

**Response** — `IngestPDFResponse`

| Field                 | Type     | Description                                    |
| --------------------- | -------- | ---------------------------------------------- |
| `success`             | boolean  | Whether the ingestion completed                |
| `source_file`         | string   | Original filename                              |
| `file_hash`           | string   | SHA-256 (or similar) hash of the uploaded file |
| `total_records_found` | integer  | Records extracted from the PDF                 |
| `uploaded`            | integer  | New records inserted                           |
| `skipped_duplicates`  | integer  | Duplicate records skipped                      |
| `failed`              | integer  | Records that failed to parse/insert             |
| `errors`              | string[] | List of error messages                         |
| `message`             | string   | Summary message                                |

**Example response:**

```json
{
  "success": true,
  "source_file": "projects_2024.pdf",
  "file_hash": "a1b2c3d4e5f6...",
  "total_records_found": 45,
  "uploaded": 42,
  "skipped_duplicates": 3,
  "failed": 0,
  "errors": [],
  "message": "Successfully uploaded 42 records from projects_2024.pdf"
}
```

**curl:**

```bash
curl -X POST http://localhost:8000/novelty/ingest-pdf \
  -F "file=@projects_2024.pdf" \
  -F "force_reprocess=true"
```

---

### `GET /novelty/search`

Search for similar projects by title and keywords. Useful for quick similarity lookups without a full novelty evaluation.

**Query parameters:**

| Parameter    | Type   | Required | Default | Description                               |
| ------------ | ------ | -------- | ------- | ----------------------------------------- |
| `title`      | string | **Yes**  | —       | Project title to search for               |
| `keywords`   | string | No       | (title) | Keywords (space-separated); falls back to auto-extracted keywords from title |
| `top_k`      | int    | No       | `5`     | Number of results to return               |

**Response** — `ProjectSearchResponse`

| Field             | Type       | Description                                              |
| ----------------- | ---------- | -------------------------------------------------------- |
| `success`         | boolean    | Always `true` on success                                 |
| `input_title`     | string     | The title that was searched                              |
| `input_keywords`  | string[]   | The keywords used in the search                          |
| `novelty_score`   | float      | Computed novelty score (0–100)                           |
| `risk_level`      | string     | `"high novelty"`, `"moderate novelty"`, or `"low novelty"` |
| `closest_matches` | object[]   | Similar projects found                                   |
| `recommendation`  | string     | Actionable recommendation based on the score             |

**`closest_matches[]` — `ProjectSearchResult` schema**

| Field             | Type     | Description                               |
| ----------------- | -------- | ----------------------------------------- |
| `id`              | string   | Internal ID                               |
| `title`           | string   | Project title                             |
| `keywords`        | string[] | Project keywords/tags                     |
| `similarity`      | float    | Semantic similarity score (0–1)           |
| `keyword_overlap` | float    | Fraction of input keywords that matched   |

**Risk level & recommendation mapping:**

| Novelty Score | Risk Level        | Recommendation |
| ------------- | ----------------- | -------------- |
| ≥ 70          | `"high novelty"`  | _"The project shows high novelty. Proceed with confidence."_ |
| 40–69         | `"moderate novelty"` | _"The project has moderate similarity to existing records. Consider narrowing the method, target users, or technical approach."_ |
| < 40          | `"low novelty"`   | _"The project has strong overlap with existing records. Consider differentiating the scope, technology, or application domain."_ |

**Example:**

```http
GET /novelty/search?title=Blockchain%20voting&keywords=blockchain%20voting%20security&top_k=3
```

```json
{
  "success": true,
  "input_title": "Blockchain voting",
  "input_keywords": ["blockchain", "voting", "security"],
  "novelty_score": 32.15,
  "risk_level": "low novelty",
  "closest_matches": [
    {
      "id": "abc-123",
      "title": "Blockchain-based e-voting system",
      "keywords": ["blockchain", "e-voting", "security"],
      "similarity": 0.89,
      "keyword_overlap": 1.0
    },
    {
      "id": "def-456",
      "title": "Secure online voting platform",
      "keywords": ["voting", "security", "web"],
      "similarity": 0.62,
      "keyword_overlap": 0.67
    }
  ],
  "recommendation": "The project has strong overlap with existing records. Consider differentiating the scope, technology, or application domain."
}
```

**curl:**

```bash
curl "http://localhost:8000/novelty/search?title=Blockchain+voting&keywords=blockchain+voting+security&top_k=3"
```

---

## Data Models

| Model                   | Endpoint(s)                       | Description                              |
| ----------------------- | --------------------------------- | ---------------------------------------- |
| `PingResponse`          | `GET /ping`                       | Health check status                      |
| `ChatRequest`           | `POST /chat`                      | User message + project context           |
| `ChatResponse`          | `POST /chat`                      | AI assistant reply                       |
| `NoveltyRequest`        | `POST /novelty`                   | Full novelty evaluation input            |
| `NoveltyResponse`       | `POST /novelty`                   | Full novelty evaluation result           |
| `DimensionScores`       | (embedded in `NoveltyResponse`)   | 4-dimension innovation breakdown         |
| `ClosestMatch`          | (embedded in `NoveltyResponse`)   | Single similar project match             |
| `MatchedTag`            | (embedded in `NoveltyResponse`)   | Matched keyword with similarity          |
| `KeywordBreakdown`      | (embedded in `NoveltyResponse`)   | Per-keyword scoring breakdown            |
| `IngestPDFResponse`     | `POST /novelty/ingest-pdf`        | PDF ingestion stats                      |
| `ProjectSearchResult`   | (embedded in `ProjectSearchResponse`) | Match from search endpoint           |
| `ProjectSearchResponse` | `GET /novelty/search`             | Quick search result                      |

### Field reference

#### `PingResponse`

| Field    | Type   | Description   |
| -------- | ------ | ------------- |
| `status` | string | Always `"ok"` |

---

#### `ChatRequest`

| Field                  | Type                | Default  | Description                                |
| ---------------------- | ------------------- | -------- | ------------------------------------------ |
| `input`                | `string`            | —        | User's question or goal **(required)**     |
| `title`                | `string \| None`    | `null`   | Project title                              |
| `tags`                 | `list[string] \| None` | `null` | Project tags / keywords                    |
| `score_or_result`      | `string \| None`    | `null`   | Novelty score text, e.g. `"72.4 (high novelty)"` |
| `matches_or_popularity`| `string \| None`    | `null`   | Match info text, e.g. `"2 similar projects"` |

---

#### `ChatResponse`

| Field      | Type     | Description               |
| ---------- | -------- | ------------------------- |
| `response` | `string` | Litmus Guide reply text   |

---

#### `NoveltyRequest`

| Field         | Type                  | Default  | Description                    |
| ------------- | --------------------- | -------- | ------------------------------ |
| `title`       | `string`              | —        | Project title **(required)**   |
| `description` | `string`              | —        | Project description **(required)** |
| `tags`        | `list[string] \| None`| `null`   | User-provided tags             |

---

#### `NoveltyResponse`

| Field                  | Type                     | Description                                            |
| ---------------------- | ------------------------ | ------------------------------------------------------ |
| `novelty_score`        | `float`                  | Overall score 0–100                                    |
| `level`                | `string`                 | `"Derivative"` / `"Incremental"` / `"Disruptive"` / `"Transformative"` |
| `dimension_scores`     | `DimensionScores \| None`| Breakdown across 4 innovation dimensions                |
| `confidence`           | `float`                  | Confidence in score (0–1)                              |
| `semantic_similarity`  | `float`                  | Semantic similarity to nearest match (0–1)             |
| `semantic_novelty`     | `float`                  | 1 − `semantic_similarity`                              |
| `tag_similarity`       | `float`                  | Combined fuzzy + vector tag overlap (0–1)              |
| `tag_vector_similarity`| `float`                  | Vector-based tag similarity component (0–1)            |
| `tag_novelty`          | `float`                  | 1 − `tag_similarity`                                   |
| `closest_matches`      | `list[ClosestMatch]`     | Top similar projects                                   |
| `matched_tags`         | `list[MatchedTag]`       | Tags that matched with similarity scores               |
| `generated_keywords`   | `list[string]`           | AI-extracted keywords                                  |
| `keyword_breakdown`    | `list[KeywordBreakdown]` | Per-keyword breakdown with scores                      |
| `explanation`          | `string`                 | Human-readable explanation                             |

---

#### `DimensionScores`

| Field                        | Type    | Range | Description                              |
| ---------------------------- | ------- | ----- | ---------------------------------------- |
| `technical_originality`      | `int`   | 0–30  | Novelty of the technical approach        |
| `problem_solution_fit`       | `int`   | 0–30  | How well the problem is addressed        |
| `user_operational_impact`    | `int`   | 0–20  | Ease of use and integration              |
| `scalability_future_proofing`| `int`   | 0–20  | Adaptability across contexts             |

---

#### `ClosestMatch`

| Field        | Type            | Description                     |
| ------------ | --------------- | ------------------------------- |
| `id`         | `string`        | Internal project ID             |
| `title`      | `string`        | Project title                   |
| `tags`       | `list[string]`  | Project tags                    |
| `similarity` | `float`         | Semantic similarity score (0–1) |

---

#### `MatchedTag`

| Field               | Type                  | Description                          |
| ------------------- | --------------------- | ------------------------------------ |
| `generated_keyword` | `string`              | The input keyword that matched       |
| `matched_tag`       | `string \| None`      | The DB tag it matched to             |
| `similarity`        | `float`               | Fuzzy match similarity score (0–1)   |

---

#### `KeywordBreakdown`

| Field                    | Type                  | Description                                      |
| ------------------------ | --------------------- | ------------------------------------------------ |
| `keyword`                | `string`              | The keyword being analyzed                       |
| `category`               | `string`              | `"generic"` / `"context"` / `"technical"` / `"core"` |
| `weight`                 | `float`               | Weight tier: 0.1 / 0.3 / 0.8 / 1.0               |
| `tag_frequency_popularity`| `float`              | How common this tag is in the DB (0–1)            |
| `match_quality`          | `float`               | Fuzzy match quality score (0–1)                  |
| `match_count`            | `int`                 | Estimated number of DB matches                   |
| `specificity_score`      | `float`               | Token-level specificity (0–1)                    |
| `fuzzy_score`            | `float`               | Raw fuzzy match score against best DB tag        |
| `vector_score`           | `float`               | Cosine similarity to matched keyword embeddings  |
| `combined_similarity`    | `float`               | 0.5 × fuzzy + 0.5 × vector                       |
| `matched_tag`            | `string \| None`      | Best matching DB tag                             |
| `matched_tag_similarity` | `float`               | Similarity to the matched tag                    |
| `novelty`                | `float`               | 1 − `combined_similarity`                        |
| `similarity`             | `float`               | Deprecated alias for fuzzy similarity            |

---

#### `IngestPDFResponse`

| Field                 | Type            | Description                                   |
| --------------------- | --------------- | --------------------------------------------- |
| `success`             | `bool`          | Whether ingestion completed                   |
| `source_file`         | `string`        | Original filename                             |
| `file_hash`           | `string`        | Hash of uploaded file                         |
| `total_records_found` | `int`           | Records extracted from PDF                    |
| `uploaded`            | `int`           | New records inserted                          |
| `skipped_duplicates`  | `int`           | Duplicate records skipped                     |
| `failed`              | `int`           | Records that failed to insert                 |
| `errors`              | `list[string]`  | Error messages                                |
| `message`             | `string`        | Human-readable summary                        |

---

#### `ProjectSearchResult`

| Field             | Type            | Description                               |
| ----------------- | --------------- | ----------------------------------------- |
| `id`              | `string`        | Internal project ID                       |
| `title`           | `string`        | Project title                             |
| `keywords`        | `list[string]`  | Project tags / keywords                   |
| `similarity`      | `float`         | Semantic similarity to query (0–1)        |
| `keyword_overlap` | `float`         | Fraction of input keywords matched (0–1)  |

---

#### `ProjectSearchResponse`

| Field             | Type                     | Description                                |
| ----------------- | ------------------------ | ------------------------------------------ |
| `success`         | `bool`                   | Always `true` on success                   |
| `input_title`     | `string`                 | The searched title                         |
| `input_keywords`  | `list[string]`           | Keywords used in search                    |
| `novelty_score`   | `float`                  | Computed novelty 0–100                     |
| `risk_level`      | `string`                 | `"high novelty"` / `"moderate novelty"` / `"low novelty"` |
| `closest_matches` | `list[ProjectSearchResult]` | Matching projects                      |
| `recommendation`  | `string`                 | Actionable recommendation                  |

---

## Error Handling

Errors are returned as standard HTTP responses:

| Status Code | Meaning          | Typical Cause                                      |
| ----------- | ---------------- | -------------------------------------------------- |
| `400`       | Bad Request      | Missing required field, invalid file type (non-PDF), empty title |
| `500`       | Internal Server  | Backend exception (DB failure, embedding error, LLM failure) |

**Error body format:**

```json
{
  "detail": "Title is required"
}
```

---

## Rate Limiting

There is **no rate limiting** currently implemented. The API is intended for internal / development use. Add rate limiting before exposing to production.

---

## Client Integration Tips

- **Novelty score (0–100)** — Higher means more novel. Scores map to: Derivative (0–25), Incremental (26–50), Disruptive (51–75), Transformative (76–100). A score of 70+ is in the Disruptive range.
- **Chat context** — Pass the `score_or_result` and `matches_or_popularity` fields into `POST /chat` so the Litmus Guide can give contextual advice.
- **Search vs. Evaluate** — Use `GET /novelty/search` for lightweight lookups, `POST /novelty` for the full scored evaluation with AI-generated keywords and explanation.
- **PDF ingestion** — Before evaluating, make sure your knowledge base is populated via `POST /novelty/ingest-pdf`. The endpoint handles deduplication by file hash.
