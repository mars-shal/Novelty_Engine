# Litmus API Documentation

## Overview

Litmus evaluates the novelty of project titles and descriptions against a knowledge base of existing projects. It uses an AI assistant (Litmus Guide) to help users interpret results and improve their proposals.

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
| `department`  | string or null | No       | Department or academic unit                     |
| `tags`        | string[] or null | No     | Optional user-provided tags                     |

**Response** — `NoveltyResponse`

| Field                 | Type        | Description                                                |
| --------------------- | ----------- | ---------------------------------------------------------- |
| `novelty_score`       | float       | Overall novelty score (0–100)                              |
| `level`               | string      | Categorical level (see below)                              |
| `confidence`          | float       | Confidence in the score (0–1)                              |
| `semantic_similarity` | float       | Semantic similarity to closest matches (0–1)               |
| `semantic_novelty`    | float       | 1 − `semantic_similarity` (0–1)                            |
| `tag_similarity`      | float       | Overlap in tags/keywords with existing projects (0–1)      |
| `tag_novelty`         | float       | 1 − `tag_similarity` (0–1)                                 |
| `closest_matches`     | object[]    | Top similar projects from the knowledge base               |
| `matched_tags`        | string[]    | Tags that matched existing records                         |
| `generated_keywords`  | string[]    | AI-generated keywords from the title and description       |
| `explanation`         | string      | Human-readable explanation of the score                    |

**Novelty levels:**

| Score Range | Level              |
| ----------- | ------------------ |
| 0–20        | Very low novelty   |
| 21–40       | Low novelty        |
| 41–60       | Moderate novelty   |
| 61–80       | High novelty       |
| 81–100      | Very high novelty  |

**`closest_matches[]` — `ClosestMatch` schema**

| Field        | Type           | Description                           |
| ------------ | -------------- | ------------------------------------- |
| `id`         | string         | Internal ID of the matched project    |
| `title`      | string         | Project title                         |
| `department` | string or null | Department                            |
| `tags`       | string[]       | Keywords/tags                         |
| `similarity` | float          | Semantic similarity score (0–1)       |

**Example request:**

```json
{
  "title": "AI-powered crop disease detection using drone imagery",
  "description": "This project uses convolutional neural networks on multispectral drone imagery to detect early-stage fungal infections in maize crops.",
  "department": "Computer Science",
  "tags": ["deep learning", "agriculture", "drones"]
}
```

**Example response:**

```json
{
  "novelty_score": 72.4,
  "level": "High novelty",
  "confidence": 0.85,
  "semantic_similarity": 0.28,
  "semantic_novelty": 0.72,
  "tag_similarity": 0.35,
  "tag_novelty": 0.65,
  "closest_matches": [
    {
      "id": "proj-042",
      "title": "Plant disease classification using deep learning",
      "department": "Information Technology",
      "tags": ["deep learning", "plant disease", "classification"],
      "similarity": 0.31
    },
    {
      "id": "proj-107",
      "title": "Drone-based crop health monitoring system",
      "department": "Agricultural Engineering",
      "tags": ["drones", "crop monitoring", "remote sensing"],
      "similarity": 0.25
    }
  ],
  "matched_tags": ["deep learning"],
  "generated_keywords": ["AI", "Crop", "Disease", "Detection", "Drone", "Imaging"],
  "explanation": "The project shows high novelty. While deep learning in agriculture is known, the specific combination of drones, multispectral imaging, and maize crop disease detection is relatively unique in the knowledge base."
}
```

**curl:**

```bash
curl -X POST http://localhost:8000/novelty \
  -H "Content-Type: application/json" \
  -d '{
    "title": "AI-powered crop disease detection using drone imagery",
    "description": "This project uses convolutional neural networks on multispectral drone imagery to detect early-stage fungal infections in maize crops.",
    "department": "Computer Science",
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
| `department`      | string  | No       | Default department assigned to all extracted records |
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
  -F "department=Computer Science" \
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
| `department` | string | No       | —       | Filter results to a specific department   |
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

| Field             | Type           | Description                               |
| ----------------- | -------------- | ----------------------------------------- |
| `id`              | string         | Internal ID                               |
| `title`           | string         | Project title                             |
| `keywords`        | string[]       | Project keywords/tags                     |
| `department`      | string or null | Department                                |
| `similarity`      | float          | Semantic similarity score (0–1)           |
| `keyword_overlap` | float          | Fraction of input keywords that matched   |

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
      "department": "Computer Science",
      "similarity": 0.89,
      "keyword_overlap": 1.0
    },
    {
      "id": "def-456",
      "title": "Secure online voting platform",
      "keywords": ["voting", "security", "web"],
      "department": "Information Technology",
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
| `ChatResponse`          | `POST /chat`                      | Litmus Guide assistant reply             |
| `NoveltyRequest`        | `POST /novelty`                   | Full novelty evaluation input            |
| `NoveltyResponse`       | `POST /novelty`                   | Full novelty evaluation result           |
| `ClosestMatch`          | (embedded in `NoveltyResponse`)   | Single similar project match             |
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
| `department`  | `string \| None`      | `null`   | Department / academic unit     |
| `tags`        | `list[string] \| None`| `null`   | User-provided tags             |

---

#### `NoveltyResponse`

| Field                | Type              | Description                                       |
| -------------------- | ----------------- | ------------------------------------------------- |
| `novelty_score`      | `float`           | Overall score 0–100                               |
| `level`              | `string`          | `"Very low novelty"` / `"Low novelty"` / `"Moderate novelty"` / `"High novelty"` / `"Very high novelty"` |
| `confidence`         | `float`           | Confidence in score (0–1)                         |
| `semantic_similarity`| `float`           | Semantic similarity to nearest match (0–1)        |
| `semantic_novelty`   | `float`           | 1 − `semantic_similarity`                         |
| `tag_similarity`     | `float`           | Tag overlap with existing records (0–1)           |
| `tag_novelty`        | `float`           | 1 − `tag_similarity`                              |
| `closest_matches`    | `list[ClosestMatch]` | Top similar projects                            |
| `matched_tags`       | `list[string]`    | Tags that matched existing records                |
| `generated_keywords` | `list[string]`    | AI-extracted keywords                             |
| `explanation`        | `string`          | Human-readable explanation                        |

---

#### `ClosestMatch`

| Field        | Type                  | Description                     |
| ------------ | --------------------- | ------------------------------- |
| `id`         | `string`              | Internal project ID             |
| `title`      | `string`              | Project title                   |
| `department` | `string \| None`      | Department                      |
| `tags`       | `list[string]`        | Project tags                    |
| `similarity` | `float`               | Semantic similarity score (0–1) |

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

| Field             | Type                  | Description                               |
| ----------------- | --------------------- | ----------------------------------------- |
| `id`              | `string`              | Internal project ID                       |
| `title`           | `string`              | Project title                             |
| `keywords`        | `list[string]`        | Project tags / keywords                   |
| `department`      | `string \| None`      | Department                                |
| `similarity`      | `float`               | Semantic similarity to query (0–1)        |
| `keyword_overlap` | `float`               | Fraction of input keywords matched (0–1)  |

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

- **Novelty score (0–100)** — Higher means more novel. A score of 70+ is considered highly novel.
- **Chat context** — Pass the `score_or_result` and `matches_or_popularity` fields into `POST /chat` so the Litmus Guide can give contextual advice.
- **Search vs. Evaluate** — Use `GET /novelty/search` for lightweight lookups, `POST /novelty` for the full scored evaluation with AI-generated keywords and explanation.
- **PDF ingestion** — Before evaluating, make sure your knowledge base is populated via `POST /novelty/ingest-pdf`. The endpoint handles deduplication by file hash.
