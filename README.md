# Litmus

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.14%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Repository](https://img.shields.io/badge/GitHub-AtomicPositron%2FNovelty__Engine-181717?logo=github&logoColor=white)](https://github.com/AtomicPositron/Novelty_Engine)

Litmus is a FastAPI service for evaluating the novelty of academic project ideas. It compares a project title and description against an existing project knowledge base using semantic embeddings and keyword analysis, then returns a novelty score, related projects, recommendations, and an AI-generated explanation.

![Litmus architecture](docs/architecture.svg)

## Repository

This project is hosted at [`AtomicPositron/Novelty_Engine`](https://github.com/AtomicPositron/Novelty_Engine).

## Features

- Semantic similarity search using a local ONNX embedding model
- Keyword overlap and weighted scoring
- Novelty evaluation with explanations and suggested titles
- Similar-project search without a full evaluation
- PDF ingestion for building the project knowledge base
- Conversational guidance through the Groq API
- Supabase/PostgreSQL storage with `pgvector`

## Tech stack

- **API:** FastAPI and Uvicorn
- **Embeddings:** ONNX Runtime and `bge-small-en-v1.5-onnx-q`
- **LLM:** Groq API
- **Database:** Supabase PostgreSQL with `pgvector`
- **PDF processing:** `pdfplumber` and `pypdfium2`
- **Deployment:** Render
- **Package management:** `uv`

## Requirements

- Python 3.14 or later
- [`uv`](https://docs.astral.sh/uv/)
- A Supabase project with a connection string or project URL and key
- A Groq API key

## Getting started

### 1. Install the project

```bash
git clone https://github.com/AtomicPositron/Novelty_Engine.git
cd Novelty_Engine

uv venv
source .venv/bin/activate
uv sync
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```dotenv
GROQ_API_KEY=your-groq-api-key
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-key
# HF_TOKEN=optional-huggingface-token
# PORT=8000
```

| Variable | Required | Description |
| --- | --- | --- |
| `GROQ_API_KEY` | Yes | API key used for keyword generation, explanations, title suggestions, and chat. |
| `SUPABASE_URL` | Yes | URL of the Supabase project. |
| `SUPABASE_KEY` | Yes | Supabase API key. |
| `HF_TOKEN` | No | Hugging Face token that can speed up model downloads. |
| `PORT` | No | Port used by the server. Defaults to `8000`; Render provides this automatically. |

The embedding model is downloaded automatically on first startup and cached under `/tmp/embedding_model/`.

### 3. Set up the database

Run [`supabase/migration.sql`](supabase/migration.sql) against your Supabase database. The migration enables `pgvector` and creates the tables and vector-search functions used by the service.

For example:

```bash
psql "$SUPABASE_CONNECTION_STRING" -f supabase/migration.sql
```

## Run locally

Start the development server with automatic reload:

```bash
uv run uvicorn main:app --reload
```

The API is available at <http://localhost:8000>. FastAPI also provides interactive documentation at:

- Swagger UI: <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>

To run the application using the module entry point instead:

```bash
uv run python main.py
```

## API overview

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/ping` | Returns a service health status. |
| `POST` | `/novelty` | Evaluates a project title and description. |
| `GET` | `/novelty/search` | Finds similar projects by title and optional keywords. |
| `POST` | `/novelty/ingest-pdf` | Parses and imports project records from a PDF upload. |
| `POST` | `/chat` | Sends a question to the Litmus Guide. |
| `GET` | `/references` | Returns the current references endpoint status. |

### Evaluate a project

```bash
curl -X POST http://localhost:8000/novelty \
  -H 'Content-Type: application/json' \
  -d '{
    "title": "Accessible campus navigation assistant",
    "description": "A navigation tool that helps students with mobility needs find accessible routes around campus."
  }'
```

### Search for similar projects

```bash
curl --get 'http://localhost:8000/novelty/search' \
  --data-urlencode 'title=Accessible campus navigation assistant' \
  --data-urlencode 'keywords=accessibility, navigation, campus' \
  --data-urlencode 'top_k=5'
```

### Ingest a PDF

```bash
curl -X POST http://localhost:8000/novelty/ingest-pdf \
  -F 'file=@Bells_University_Project_Titles_Authors_Keywords.pdf'
```

Set `force_reprocess=true` when an already-ingested source should be processed again:

```bash
curl -X POST 'http://localhost:8000/novelty/ingest-pdf?force_reprocess=true' \
  -F 'file=@Bells_University_Project_Titles_Authors_Keywords.pdf'
```

See [`docs/api.md`](docs/api.md) for request and response models, field descriptions, and error handling.

## Project structure

```text
.
├── main.py                         # FastAPI application entry point
├── api/api.py                      # API routes and request handling
├── controllers/
│   ├── novelty_engine.py           # Novelty evaluation logic
│   └── project_ingestion.py        # PDF-to-database ingestion pipeline
├── models/
│   ├── database.py                 # Supabase database wrapper
│   ├── llm.py                      # Groq client
│   └── model.py                    # Pydantic request and response models
├── utils/
│   ├── algorithm.py                # Novelty scoring functions
│   ├── cache_utils.py              # In-memory caching helpers
│   ├── embedding_utils.py          # Embedding helpers
│   ├── hash_utils.py               # Title hashing and deduplication
│   ├── keyword_utils.py            # Keyword and title normalization
│   ├── pdf_utils.py                # PDF text extraction
│   ├── project_parser.py           # Project record parsing
│   └── vectoriser.py               # ONNX embedding model wrapper
├── supabase/migration.sql          # Database schema and vector functions
├── docs/api.md                     # Detailed API documentation
├── docs/architecture.svg           # Architecture diagram used in this README
├── render.yaml                     # Render deployment configuration
├── requirements.txt                # Deployment dependencies
└── pyproject.toml                  # Project metadata and development dependencies
```

## Testing

Run the test suite with:

```bash
uv run pytest -v
```

The tests cover the novelty engine, embeddings, scoring utilities, keyword processing, hashing, PDF ingestion, and API routes.

## Deployment on Render

The repository includes [`render.yaml`](render.yaml) for Render Blueprint deployments. The service uses:

- Python 3.14
- `pip install -r requirements.txt` as the build command
- `uvicorn main:app --host 0.0.0.0 --port $PORT` as the start command
- Environment variables configured in the Render dashboard

Add `GROQ_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`, and optionally `HF_TOKEN` when creating the service. The embedding model runs through ONNX Runtime, so no GPU is required.

## License

This project is licensed under the [MIT License](LICENSE).
