# ForestOfRAG

ForestOfRAG is a self-hosted, notebook-style RAG system. Add PDFs or web pages to a notebook, ask questions, and get Markdown answers with citations that point back to the exact source passage. All models are open-weight and run on [Modal](https://modal.com) serverless GPUs, so nothing is sent to a hosted LLM API and idle GPU containers shut down.

![Landing page tour](docs/showcase/landing.gif)

## Showcase

### Organize sources into notebooks

Create notebooks with a description and cover image, sort them, and switch between grid and list views. Each card shows its source count and encryption level.

![Creating a notebook and switching to list view](docs/showcase/notebooks.gif)

### Choose how much to encrypt

Generate a key in the browser, save it, and pick an encryption level for new notebooks.

![Generating a key and enabling encryption](docs/showcase/encryption.gif)

### From document to cited answer

Every stage reports its status, from parsing a source to writing the answer.

![Ingestion and retrieval pipeline stages](docs/showcase/pipeline.gif)

## Features

- **Hybrid retrieval:** vector search and keyword matching run in parallel for each rewritten query.
- **Parent-child chunking:** search uses small chunks for precision, and the model reads the larger parent chunks for context. Tables are kept whole.
- **Reranking:** a cross-encoder keeps the 10 best parent chunks per query.
- **Traceable citations:** each citation carries its source ID, chunk ID and supporting text.
- **Image understanding:** figures in PDFs are captioned, so their content is searchable.
- **Conversation memory:** older messages are replaced by summaries once the context passes 8,000 tokens.
- **Optional encryption:** AES-256-GCM with a key you supply.

## Architecture

```mermaid
flowchart LR
    U[Browser] <-->|tRPC + SSE| W[Next.js web app]
    W -->|enqueue source| R[(Redis)]
    R --> I[Ingestion workers x3]
    W <-->|POST /chat, SSE| Q[Retrieval worker<br/>FastAPI]
    I <--> M[Modal<br/>serverless GPUs]
    Q <--> M
    I --> D[(Supabase<br/>Postgres + pgvector, Storage)]
    Q <--> D
    W <--> D
```

**Ingestion**

1. The web app queues a PDF or URL in Redis, and one of three workers picks it up.
2. Marker parses PDFs in parallel batches of pages. Exa extracts text from web pages.
3. Florence-2 captions any images.
4. Text is split into 2,000-character parents and 500-character children.
5. BGE-M3 embeds the children, and everything is stored in Postgres.

**Retrieval**

1. The LLM rewrites the question into up to five search queries, using the conversation so far.
2. Vector and keyword searches find matching child chunks, which are expanded to their parents.
3. The reranker orders the parents by relevance.
4. The LLM picks out the supporting passages, then writes an answer that cites them.

### Models

| Role                        | Model                            | Modal hardware |
| --------------------------- | -------------------------------- | -------------- |
| PDF parsing                 | Marker                           | L4             |
| Image captioning            | Florence-2 Large                 | L4             |
| Embeddings, ingestion       | BGE-M3 (1024 dimensions)         | T4             |
| Embeddings, queries         | BGE-M3                           | CPU            |
| Reranking                   | mxbai-rerank-large-v2            | L4             |
| Query rewriting and answers | Qwen2.5-14B-Instruct-AWQ on vLLM | L4             |

To swap a model, edit [modal_service.py](packages/modal_services/modal_services/modal_service.py) and redeploy. A new embedding model must output 1024 dimensions, or the `DocumentChunk.embedding` column has to change with it.

## Tech stack

| Layer     | Tools                                                      |
| --------- | ---------------------------------------------------------- |
| Web       | Next.js 16, React 19, Tailwind CSS 4, tRPC 11, Better Auth |
| Workers   | Python 3.12, FastAPI, Prisma Client Python                 |
| Data      | Supabase (Postgres, pgvector, pg_trgm, Storage), Redis     |
| Inference | Modal, vLLM                                                |
| Tooling   | Turborepo, npm workspaces, uv, Docker Compose              |

## Getting started

### Prerequisites

- Node.js 20.9+ and npm
- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Docker
- Accounts for [Supabase](https://supabase.com), [Modal](https://modal.com) and [Exa](https://exa.ai) (Exa is used for web page sources)

### 1. Configure

```bash
git clone https://github.com/ninjakedari/Forest-Of-RAG.git
cd Forest-Of-RAG
cp .env.example .env
```

Fill in `.env`:

| Variable                                                    | Purpose                                |
| ----------------------------------------------------------- | -------------------------------------- |
| `DATABASE_URL`, `DIRECT_URL`                                | Pooled and direct Postgres connections |
| `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | Supabase project and file storage      |
| `BETTER_AUTH_SECRET`, `BETTER_AUTH_URL`                     | Session signing and auth endpoint      |
| `NEXT_PUBLIC_API_URL`                                       | tRPC endpoint used by the browser      |
| `REDIS_URL`                                                 | Ingestion queue and source status      |
| `RETRIEVAL_API`                                             | Chat endpoint of the retrieval worker  |
| `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`                      | Modal credentials                      |
| `EXA_API_KEY`                                               | Web page extraction                    |

The host names in `.env.example` are for Docker Compose. To run the apps directly on your machine, use:

```bash
REDIS_URL="redis://localhost:6379"
RETRIEVAL_API="http://localhost:8002/chat"
```

### 2. Set up

This installs dependencies, applies the database migrations and deploys the models to Modal. The first deploy takes a while because model weights are baked into the images.

```bash
npm run repo:setup
```

### 3. Run

With Docker Compose:

```bash
docker compose up --build
```

Or in development mode, with only Redis in Docker:

```bash
docker compose up -d redis
npm run dev
```

Open <http://localhost:3001>.

## Encryption levels

| Level         | Encrypted at rest                          | Search           |
| ------------- | ------------------------------------------ | ---------------- |
| Not encrypted | Nothing                                    | Vector + keyword |
| Simple        | Messages, source content and parent chunks | Vector + keyword |
| Advanced      | Everything in Simple, plus child chunks    | Vector only      |

The key is kept in your browser's local storage. It is sent with uploads and questions so the workers can encrypt and decrypt content, so serve the app over HTTPS and restrict access to Redis. Embeddings and extracted images are not encrypted at any level. Deleting the key permanently deletes the data encrypted with it.

## Project structure

```text
apps/
  web/                Next.js UI, auth and tRPC API
  ingestion-worker/   Parsing, chunking and embedding
  retrieval-worker/   Search, reranking and answers
packages/
  database/           Prisma schema and migrations
  modal_services/     GPU model definitions
  ui/                 Shared React components
```

## Development

| Command               | Description                    |
| --------------------- | ------------------------------ |
| `npm run dev`         | Start all apps in watch mode   |
| `npm run build`       | Build for production           |
| `npm run lint`        | Lint all workspaces            |
| `npm run check-types` | Type-check TypeScript          |
| `npm run format`      | Format TypeScript and Markdown |

See [FORMATTING.md](FORMATTING.md) for Python formatting and pre-commit hooks.

## Status

Uploading sources and chatting are available through the tRPC API (`sourcesRouter` and `messagesRouter`). The web page for an individual notebook is not in this repository yet.
