# litmus

Novelty evaluation engine for academic projects. Given a project title and description, it scores novelty against a knowledge base of existing projects using semantic embeddings and keyword analysis, and provides an AI-generated explanation via Groq.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Runtime | Python 3.14, FastAPI, Uvicorn |
| Embeddings | ONNX Runtime + `bge-small-en-v1.5-onnx-q` (local, no GPU needed) |
| LLM | Groq API (Llama/Mixtral) for keyword generation and chat |
| Database | Supabase (PostgreSQL + pgvector) |
| Vector Search | pgvector HNSW index, cosine similarity |
| PDF Ingestion | pdfplumber + pypdfium2 |
| Deployment | Render (free tier, 512 MB) |

## Architecture

```
Request → FastAPI (main.py)
            │
            ├─ /ping              → health check
            ├─ /chat              → Litmus Guide (Groq)
            ├─ /novelty           → NoveltyEngine
            │   ├─ embed title/description via Vectoriser (ONNX)
            │   ├─ vector search in Supabase (pgvector)
            │   ├─ keyword overlap analysis
            │   ├─ scoring: Algorithm (popularity, tagScore, similarityNovelty)
            │   └─ explanation via Groq
            ├─ /novelty/ingest-pdf → parse PDF → embed → store
            └─ /novelty/search     → quick lookup by title/keywords
```

## Setup

```bash
# Clone and enter
git clone https://github.com/AtomicPositron/Novelty_Engine.git
cd Novelty_Engine

# Create virtual environment
uv venv
source .venv/bin/activate

# Install dependencies
uv sync

# Copy environment template
cp .env.example .env
# Fill in GROQ_API_KEY, SUPABASE_URL, SUPABASE_KEY
```

### Database

Run `supabase/migration.sql` against your Supabase project to create the `projects` and `project_knowledge_base` tables with the pgvector extension and match functions.

```bash
psql "$SUPABASE_CONNECTION_STRING" -f supabase/migration.sql
```

## Configuration

Environment variables (`.env`):

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | Yes | API key for Groq LLM |
| `SUPABASE_URL` | Yes | Supabase project URL |
| `SUPABASE_KEY` | Yes | Supabase anon/service key |
| `HF_TOKEN` | No | HuggingFace token (speeds up model download) |
| `PORT` | No | Server port (default 8000, Render sets this) |

The embedding model (`bge-small-en-v1.5-onnx-q`) downloads automatically from HuggingFace to `/tmp/embedding_model/` on first startup. No manual download needed.

## Running

```bash
# Development
uv run uvicorn main:app --reload

# Production
uvicorn main:app --host 0.0.0.0 --port $PORT
```

## API

Full documentation at [docs/api.md](docs/api.md). Quick reference:

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/ping` | Health check |
| POST | `/novelty` | Full novelty evaluation |
| GET | `/novelty/search` | Quick novelty lookup |
| POST | `/novelty/ingest-pdf` | Ingest projects from PDF |
| POST | `/chat` | Talk to the Litmus Guide |

## Deployment (Render)

The project includes `render.yaml` for Render Blueprint deployment:

- **Runtime**: Python 3.14
- **Build**: `pip install -r requirements.txt`
- **Start**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Memory**: 512 MB (free tier)

The embedding model runs locally via ONNX Runtime (no compilation needed). All dependencies ship as pre-built wheels.

## Project Structure

```
├── main.py                  # FastAPI app, CORS, entry point
├── api/api.py               # Route handlers
├── controllers/
│   ├── novelty_engine.py    # Core novelty scoring logic
│   └── project_ingestion.py # PDF → database pipeline
├── models/
│   ├── model.py             # Pydantic request/response schemas
│   ├── database.py          # Supabase client wrapper
│   └── llm.py               # Groq chat client
├── utils/
│   ├── vectoriser.py        # ONNX embedding model wrapper
│   ├── algorithm.py         # Scoring functions
│   ├── embedding_utils.py   # Embedding caching helpers
│   ├── keyword_utils.py     # Title/keyword normalization
│   ├── hash_utils.py        # Title hashing for dedup
│   ├── cache_utils.py       # LRU cache
│   ├── pdf_utils.py         # PDF text extraction
│   └── project_parser.py    # PDF project entry parser
├── supabase/migration.sql   # Database schema + pgvector
├── render.yaml              # Render deploy config
├── requirements.txt         # Pinned deps with hashes
└── pyproject.toml           # Project metadata
```

## Testing

```bash
uv run pytest -v
```

Tests cover the novelty engine, vectoriser, algorithm, keyword utils, embedding utils, hash utils, project ingestion, and API endpoints.
