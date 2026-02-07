# Resume Analytics Service

Uploads a list of resume PDFs, extracts structured data, stores it in a
database, and lets you query it through an API.

## Setup

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run locally

```
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

Database file `resume_analytics.db` is created in this folder.

## Ingest resumes

```
curl -X POST "http://localhost:8000/ingest" \
  -F "files=@/path/to/resume1.pdf" \
  -F "files=@/path/to/resume2.pdf"
```

## Query

List resumes:

```
curl "http://localhost:8000/resumes"
```

Search by keyword:

```
curl "http://localhost:8000/resumes?query=python"
```

Ask questions:

```
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"query": "skills of Jane Doe"}'
```

## Database schema (SQLite)

Tables created:

- `resumes` (id, filename, uploaded_at, summary, text, raw_json)
- `contacts` (resume_id, name, email, phone, location, linkedin, github)
- `skills` (resume_id, name)

## Host on your server

Use the same `uvicorn` command behind a process manager (systemd, pm2) or
Docker, and expose port `8000` (or reverse proxy with Nginx).
