# BeatBuddy Pipeline V3 (SOTA 2026)

O BeatBuddy Pipeline V3 é o estado da arte na transformação de áudio em assets de bateria para o ecossistema BeatBuddy. Esta versão integra inteligência artificial generativa em todas as camadas e uma interface web moderna para controle de missão.

Documentação complementar:

- [AGENTS.md](./AGENTS.md): Arquitetura dos agentes inteligentes e validação.
- [CLAUDE.md](./CLAUDE.md): Guia de desenvolvimento, API e UI.
- [conductor/beatbuddy-frontend-plan.md](./conductor/beatbuddy-frontend-plan.md): Plano de design da interface.

## Inovações e Frontend

- **High-Tech Web UI:** Interface Next.js 15 com estética "Cyber-Tactical", glassmorphism e monitoramento de pipeline em tempo real.
- **FastAPI Backend Bridge:** Servidor de alta performance com WebSockets para streaming de logs e endpoints REST para gerenciamento de jobs.
- **Inteligência Semântica & Humanização:** Identificação de seções via IA e extração de groove original (V3 Core).
- **Missão Crítica:** Políticas de Retry e Sanity Checks automatizados.

## Instalação e Uso

### Backend & CLI
```bash
python -m pip install -e ".[dev]"
# Iniciar API
python -m beatbuddy.api.main
```

### Frontend (UI)
```bash
cd src/beatbuddy/ui
npm install
npm run dev
```

Set `NEXT_PUBLIC_BEATBUDDY_API_BASE` if the backend is not on `http://127.0.0.1:8000`.

## Backend Contract

The current frontend depends on a small stable backend surface:

- `GET /health`
- `POST /jobs`
- `GET /jobs`
- `GET /jobs/{job_id}`
- `WS /jobs/{job_id}/logs`

`POST /jobs` accepts multipart upload plus query params like `export_mode=opb` and `humanize=true`.

Example payloads used by the UI:

```json
GET /health
{"status":"online","version":"3.0.0"}
```

```json
POST /jobs
{"job_id":"demo-a1b2"}
```

```json
GET /jobs
[{"id":"demo-a1b2","created_at":"2026-04-20T12:00:00+00:00","input":"demo.wav"}]
```

```json
GET /jobs/{job_id}
{
  "job_id":"demo-a1b2",
  "status":"running",
  "progress_pct":33.3,
  "current_stage":"midi_quantizer",
  "stages":{
    "audio_ingest":"success",
    "source_separation":"success",
    "drum_transcription":"success",
    "midi_quantizer":"running"
  }
}
```

The backend treats these fields as stable for the frontend handoff: `job_id`, `status`,
`progress_pct`, `current_stage`, `stages`, `created_at`, and `input`.

## Qualidade

- **Linting:** 100% aprovado pelo `ruff`.
- **Backend:** FastAPI + Pydantic v2.
- **Frontend:** TypeScript + Tailwind + Zustand.
