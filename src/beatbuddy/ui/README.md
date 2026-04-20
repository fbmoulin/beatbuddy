# BeatBuddy UI

Next.js mission-control frontend for the BeatBuddy backend.

## Local development

```bash
npm install
npm run dev
```

By default, the UI calls `http://127.0.0.1:8000`. Override it with:

```bash
NEXT_PUBLIC_BEATBUDDY_API_BASE=http://127.0.0.1:8000
```

## Backend contract used by the UI

- `GET /health` checks backend availability.
- `POST /jobs` uploads audio and starts a pipeline job.
- `GET /jobs` lists recent jobs for the sidebar.
- `GET /jobs/{job_id}` drives status polling and progress.
- `WS /jobs/{job_id}/logs` streams live pipeline logs.

## Notes

- `createJob` now sends `export_mode=opb|multi-part` explicitly.
- WebSocket URLs are derived from `NEXT_PUBLIC_BEATBUDDY_API_BASE`; avoid hardcoding `localhost`.
