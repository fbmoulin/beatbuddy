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

## Qualidade

- **Linting:** 100% aprovado pelo `ruff`.
- **Backend:** FastAPI + Pydantic v2.
- **Frontend:** TypeScript + Tailwind + Zustand.
