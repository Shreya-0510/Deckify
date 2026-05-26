# Deckify

## Architecture Overview
- Frontend: Next.js app (UI triggers deck generation and polls job status).
- API: FastAPI service exposing `POST /api/deck/generate` and `GET /api/jobs/{id}` (plus `/api/v1/*`).
- Worker: Celery executes long-running deck generation tasks.
- Broker: Redis is used by Celery for queueing and task state transport.
- Async flow: request returns `202` with `jobId` when still processing -> frontend polls job endpoint -> on `succeeded`, use `downloadUrl` to download artifact.

## Interview Demo

### 1) Run backend stack
```powershell
cd d:\Deckify\backend; docker compose up -d --build
```

### 2) Force failures (100%)
```powershell
cd d:\Deckify\backend; $env:DECK_FAIL_PROB='1.0'; docker compose up -d --force-recreate api worker
```

### 3) Trigger deck generation (PowerShell)
```powershell
$job = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/deck/generate -ContentType 'application/json' -Body '{"templateId":1}'; $job
```

### 4) Poll job status (curl)
```bash
curl "http://localhost:8000/api/v1/jobs/<JOB_ID>"
```

### Example JSON: failed job
```json
{
  "id": "3440fc76-7899-4715-be59-cedb0179673a",
  "type": "deck_generation",
  "status": "failed",
  "progress": 100,
  "result_json": null,
  "downloadUrl": null,
  "error_text": "Injected deck failure (DECK_FAIL_PROB=1.0)",
  "started_at": "2026-02-25T15:36:07.548223Z",
  "completed_at": "2026-02-25T15:36:12.553743Z",
  "duration_ms": 5005
}
```

### Example JSON: succeeded job
```json
{
  "id": "d40feae1-4bb9-4e97-b75e-cd4c5bf62e98",
  "type": "deck_generation",
  "status": "succeeded",
  "progress": 100,
  "result_json": {
    "filename": "deck_d40feae1-4bb9-4e97-b75e-cd4c5bf62e98.txt",
    "downloadUrl": "/storage/decks/deck_d40feae1-4bb9-4e97-b75e-cd4c5bf62e98.txt"
  },
  "downloadUrl": "/storage/decks/deck_d40feae1-4bb9-4e97-b75e-cd4c5bf62e98.txt",
  "error_text": null,
  "started_at": "2026-02-25T15:36:52.500076Z",
  "completed_at": "2026-02-25T15:36:57.511265Z",
  "duration_ms": 5011
}
```
