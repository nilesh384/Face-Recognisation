# Face Search Investigation API

A production-ready face recognition and OSINT investigation platform built with FastAPI, InsightFace (ArcFace 512-d), and pgvector.

## Quick Start

### Prerequisites
- Docker + Docker Compose
- 4 GB RAM minimum (8 GB recommended for model loading)

### 1. Configure environment
```bash
cp .env.example .env
# Edit .env — set a strong SECRET_KEY at minimum
```

### 2. Start everything
```bash
docker compose up --build
```

This starts postgres, runs Alembic migrations, then starts the API on port 8000.

### 3. Create your first admin
```bash
python scripts/create_admin.py --email admin@example.com --password yourpassword
```

### 4. Get a token
```bash
curl -X POST http://localhost:8000/auth/token \
  -d "username=admin@example.com&password=yourpassword"
```

### 5. Explore the API
Open http://localhost:8000/docs

---

## API Reference

All endpoints (except `/health` and `/auth/*`) require `Authorization: Bearer <token>`.

### Auth
| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | Register a new user |
| POST | `/auth/token` | Login, returns JWT |
| GET | `/auth/me` | Current user info |

### Gallery
| Method | Path | Description |
|--------|------|-------------|
| POST | `/gallery/identities` | Create identity |
| GET | `/gallery/identities` | List identities (paginated) |
| GET | `/gallery/identities/{id}` | Get identity |
| POST | `/gallery/identities/{id}/images` | Upload face image |
| DELETE | `/gallery/identities/{id}` | Delete identity + all data |

### Search
| Method | Path | Description |
|--------|------|-------------|
| POST | `/search` | Search by face image (multipart) |
| GET | `/search/{id}` | Retrieve saved search |

### Cases (OSINT)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/cases` | Create case |
| GET | `/cases` | List cases |
| GET | `/cases/{id}` | Get case |
| PATCH | `/cases/{id}` | Update case |
| POST | `/cases/{id}/searches/{search_id}` | Attach search to case |
| GET | `/cases/{id}/searches` | List case searches |
| POST | `/cases/{id}/notes` | Add note |
| GET | `/cases/{id}/notes` | List notes |
| PATCH | `/cases/results/{result_id}/tag` | Tag result (confirmed/rejected/uncertain) |
| POST | `/cases/exif` | Extract EXIF from image |
| POST | `/cases/cluster` | Cluster faces across images |
| GET | `/cases/{id}/report.pdf` | Export PDF report |

### System
| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check + DB pool stats |
| POST | `/detect` | Debug: detect faces in image |

---

## Architecture

```
┌─────────────┐     JWT      ┌──────────────────────────────────┐
│   Client    │ ──────────── │  FastAPI (uvicorn)                │
└─────────────┘              │  ├── auth router                  │
                             │  ├── gallery router               │
                             │  ├── search router                │
                             │  ├── cases router                 │
                             │  └── health router                │
                             └──────────┬───────────────────────┘
                                        │
                    ┌───────────────────┼───────────────────┐
                    │                   │                   │
             ┌──────▼──────┐   ┌────────▼───────┐  ┌───────▼──────┐
             │  PostgreSQL  │   │  InsightFace   │  │ Local Storage│
             │  + pgvector  │   │  buffalo_l     │  │ ./data/images│
             │  HNSW index  │   │  ArcFace 512-d │  └──────────────┘
             └─────────────┘   └────────────────┘
```

### Key design decisions
- **ArcFace embeddings**: 512-d L2-normalised vectors, cosine similarity via pgvector HNSW
- **Confidence bands**: high ≥ 0.65, medium ≥ 0.45, low < 0.45 (based on ArcFace genuine/impostor distributions)
- **Auth**: HS256 JWT, argon2 password hashing, role-based (admin / investigator)
- **Rate limiting**: slowapi — 30/min on `/search`, 10/min on `/auth`
- **Concurrency**: asyncio semaphore caps parallel CPU inference tasks
- **Caching**: in-process TTL cache (cachetools) for gallery reads

---

## Development

### Run locally (DB in Docker, API local)
```bash
docker compose up postgres -d
alembic upgrade head
uvicorn app.main:app --reload
```

### Run tests
```bash
pytest tests/ -v
```

### Ingest LFW dataset
```bash
python scripts/ingest_dataset.py ./data/gallery/lfw --min-images 10 --max-identities 100
```

### Evaluate accuracy
```bash
python scripts/evaluate.py verify --pairs pairs.txt --images-dir ./data/gallery/lfw
python scripts/evaluate.py robustness --images-dir ./data/gallery/lfw --samples 50
```

---

## Environment Variables

See `.env.example` for the full list with descriptions.

Key variables:
| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | — | **Required in prod.** JWT signing key |
| `DATABASE_URL` | localhost | asyncpg connection string |
| `BLUR_THRESHOLD` | 20.0 | Laplacian variance cutoff |
| `DEFAULT_SEARCH_THRESHOLD` | 0.45 | Minimum cosine similarity |
| `FACE_ENGINE_CONCURRENCY` | 4 | Max parallel inference tasks |
| `SEARCH_RATE_LIMIT` | 30/minute | Per-IP rate limit on /search |
