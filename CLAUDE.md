# CLAUDE.md (BeatBuddy Pipeline V3)

## Comandos

```bash
# Backend / API
python -m beatbuddy.api.main

# Frontend / UI
cd src/beatbuddy/ui && npm run dev

# Testes
python -m pytest -q
python -m ruff check . --fix
```

## Arquitetura Full-Stack

### Camadas
1.  **Frontend (Next.js 15)**: UI "Cyber-Tactical" usando Zustand para estado e Framer Motion para animações.
2.  **API Bridge (FastAPI)**: Ponte assíncrona entre a Web e o Orquestrador.
3.  **Core (Orchestrator)**: Engine V3 com agentes inteligentes e validação de artefatos.

### API Endpoints
- `POST /jobs`: Inicia novo processamento (Upload WAV/MP3).
- `GET /jobs/{id}`: Status e progresso por estágio.
- `WS /jobs/{id}/logs`: Stream de logs em tempo real.

## Convenções

- **Frontend**: Seguir o padrão de componentes funcionais e hooks do React 19.
- **API**: Sempre validar inputs via Pydantic e tratar exceções com códigos HTTP apropriados.
- **Sync**: Manter modelos do `models.py` sincronizados com as definições de TypeScript no UI.
